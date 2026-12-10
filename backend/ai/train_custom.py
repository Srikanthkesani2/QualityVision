"""Train and calibrate a local product version with held-out normal images."""
import hashlib
import json
import random
import sys
from pathlib import Path

from backend.app import create_app
from backend.extensions import db
from backend.models import ModelProfile, TrainingJob


def train(job, manifest, directory):
    import numpy as np
    import torch
    from anomalib.models import Patchcore
    from PIL import Image
    from torchvision import transforms

    from .inference import QualityVisionAI
    from .inspection import InspectionEngine

    torch.manual_seed(42)
    torch.set_num_threads(2)
    images = [Path(path) for path in manifest["images"]]
    random.Random(42).shuffle(images)
    split = len(images) * 4 // 5
    (directory / "split.json").write_text(json.dumps({
        "training": [p.name for p in images[:split]],
        "calibration": [p.name for p in images[split:]],
    }))
    layers = ["layer2", "layer3"]
    wrapper = Patchcore(backbone="resnet18", layers=layers, pre_trained=False,
                        coreset_sampling_ratio=0.01, num_neighbors=9)
    model = wrapper.model.to("cpu")
    weights_path = Path(manifest["weights"])
    with weights_path.open("rb") as handle:
        checksum = hashlib.file_digest(handle, "sha256").hexdigest()
    if checksum != "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec":
        raise ValueError("ResNet-18 weights did not match the official SHA-256 checksum")
    pretrained = torch.load(weights_path, map_location="cpu", weights_only=True)
    extractor = model.feature_extractor
    extractor.load_state_dict({
        key: value if key.endswith(".num_batches_tracked") else pretrained[key.removeprefix("feature_extractor.")]
        for key, value in extractor.state_dict().items()
    }, strict=True)
    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    model.train()
    with torch.no_grad():
        for index, path in enumerate(images[:split], 1):
            with Image.open(path) as image:
                model(transform(image.convert("RGB")).unsqueeze(0))
            print(f"Training {index}/{split}")
        model.subsample_embedding(sampling_ratio=0.01)
    model.eval()
    checkpoint = directory / "checkpoint.pt"
    torch.save({
        "model_state_dict": model.state_dict(), "backbone": "resnet18", "layers": layers,
        "image_size": 224, "coreset_ratio": 0.01, "num_neighbors": 9,
        "model_version": job.version, "training_images": split,
    }, checkpoint)
    del model, wrapper, extractor, pretrained
    ai = QualityVisionAI(checkpoint)
    predictions = []
    for index, path in enumerate(images[split:], 1):
        predictions.append(ai.predict(path))
        print(f"Calibrating {index}/{len(images) - split}")
    threshold = float(np.percentile([item["anomaly_score"] for item in predictions], 95))
    pixel_reference = float(np.percentile(np.concatenate([item["anomaly_map"].ravel() for item in predictions]), 99))
    if not np.isfinite(threshold) or threshold < 0 or not np.isfinite(pixel_reference) or pixel_reference <= 0:
        raise ValueError("Calibration did not produce finite thresholds")
    calibration = directory / "threshold.json"
    calibration.write_text(json.dumps({
        "model_version": job.version, "threshold": threshold, "pixel_reference": pixel_reference,
        "calibration_images": len(predictions), "method": "normal_calibration_95th_percentile",
    }))
    del ai
    engine = InspectionEngine(model_path=checkpoint, calibration_path=calibration, heatmap_dir=directory)
    validation = engine.inspect(images[split])
    Path(validation["heatmap_image"]).unlink()
    print("Validated checkpoint and calibration on CPU")
    return checkpoint, calibration


def main(manifest_path, lock_fd):
    # Keep the inherited compute reservation open until process exit.
    import os
    os.fstat(lock_fd)
    manifest = json.loads(manifest_path.read_text())
    config = {**manifest["config"], "SEED_BUILTINS": False}
    app = create_app(config)
    with app.app_context():
        job = db.session.get(TrainingJob, manifest["id"])
        model_dir = Path(config["MODEL_FOLDER"]) / "custom" / job.token
        try:
            model_dir.mkdir(parents=True)
            checkpoint, calibration = train(job, manifest, model_dir)
            ModelProfile.query.filter_by(product_id=job.product_id, status="Ready").update({"status": "Retired"})
            db.session.add(ModelProfile(
                product_id=job.product_id, model_version=job.version,
                checkpoint_path=str(checkpoint), calibration_path=str(calibration), status="Ready",
                capture_guidelines="Use the same orientation, lighting and background as the normal reference images.",
            ))
            job.status = "Complete"
            db.session.commit()
            print(f"Activated {job.version}. No independent accuracy evaluation was performed.")
        except Exception:
            db.session.rollback()
            job.status = "Failed"
            db.session.commit()
            raise


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]))
