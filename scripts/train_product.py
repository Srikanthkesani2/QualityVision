import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
import torch

from PIL import Image
from torchvision import transforms
from anomalib.models import Patchcore

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)

from backend.ai.inference import QualityVisionAI

parser = argparse.ArgumentParser()
parser.add_argument("category", choices=["screw", "tile"])
args = parser.parse_args()

category = args.category

ROOT = Path(__file__).resolve().parents[1]
dataset = ROOT / "data/dataset" / category

model_dir = ROOT / "artifacts/models" / category
evaluation_dir = ROOT / "artifacts/evaluation" / category

model_dir.mkdir(parents=True, exist_ok=True)
evaluation_dir.mkdir(parents=True, exist_ok=True)

version = f"patchcore-{category}-v1"
checkpoint = model_dir / f"patchcore_{category}_v1.pt"

if checkpoint.exists():
    raise SystemExit(
        "Checkpoint already exists. Archive it before retraining."
    )

torch.manual_seed(42)
torch.set_num_threads(4)

images = sorted((dataset / "train/good").glob("*.png"))

if len(images) < 30:
    raise SystemExit("Insufficient normal training images")

random.Random(42).shuffle(images)

split = int(len(images) * 0.8)

training = images[:split]
calibration = images[split:]

test = sorted((dataset / "test").glob("*/*.png"))

if not test:
    raise SystemExit("Test dataset missing")

assert not set(training) & set(calibration)
assert not set(training + calibration) & set(test)

(evaluation_dir / "splits.json").write_text(
    json.dumps({
        "train": [str(p.relative_to(ROOT)) for p in training],
        "calibration": [
            str(p.relative_to(ROOT)) for p in calibration
        ],
        "test": [str(p.relative_to(ROOT)) for p in test],
    }, indent=2)
)

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    ),
])

wrapper = Patchcore(
    backbone="resnet18",
    layers=["layer2", "layer3"],
    pre_trained=True,
    coreset_sampling_ratio=0.01,
    num_neighbors=9,
)

model = wrapper.model.to("cpu")
model.train()

start = time.perf_counter()

with torch.no_grad():

    for index, path in enumerate(training, 1):

        with Image.open(path) as image:
            tensor = transform(
                image.convert("RGB")
            ).unsqueeze(0)

        model(tensor)

        if index % 10 == 0:
            print(f"Training {index}/{len(training)}")

    model.subsample_embedding(sampling_ratio=0.01)

model.eval()

torch.save({
    "model_state_dict": model.state_dict(),
    "backbone": "resnet18",
    "layers": ["layer2", "layer3"],
    "image_size": 224,
    "coreset_ratio": 0.01,
    "num_neighbors": 9,
    "model_version": version,
    "training_images": len(training),
    "training_seconds": time.perf_counter() - start,
}, checkpoint)

del model, wrapper

ai = QualityVisionAI(model_path=checkpoint)

scores = []
pixels = []

for path in calibration:

    prediction = ai.predict(path)

    scores.append(prediction["anomaly_score"])

    pixels.append(
        prediction["anomaly_map"].flatten()
    )

threshold = float(np.percentile(scores, 95))

pixel_reference = float(
    np.percentile(np.concatenate(pixels), 99)
)

assert np.isfinite(threshold)
assert np.isfinite(pixel_reference)
assert pixel_reference > 0

calibration_path = model_dir / "threshold.json"

calibration_path.write_text(json.dumps({
    "model_version": version,
    "threshold": threshold,
    "pixel_reference": pixel_reference,
    "calibration_images": len(calibration),
    "method": "normal_calibration_95th_percentile",
}, indent=2))

labels = []
predictions = []
test_scores = []
durations = []

ai.predict(test[0])

for path in test:

    start = time.perf_counter()

    result = ai.predict(path)

    durations.append(
        (time.perf_counter() - start) * 1000
    )

    score = float(result["anomaly_score"])

    labels.append(int(path.parent.name != "good"))
    predictions.append(int(score > threshold))
    test_scores.append(score)

tn, fp, fn, tp = confusion_matrix(
    labels, predictions, labels=[0, 1]
).ravel()

metrics = {
    "model_version": version,
    "dataset": f"MVTec AD {category}",
    "test_images": len(test),
    "threshold": threshold,
    "accuracy": float(
        accuracy_score(labels, predictions)
    ),
    "precision": float(
        precision_score(labels, predictions, zero_division=0)
    ),
    "recall": float(
        recall_score(labels, predictions, zero_division=0)
    ),
    "f1_score": float(
        f1_score(labels, predictions, zero_division=0)
    ),
    "image_auroc": float(
        roc_auc_score(labels, test_scores)
    ),
    "confusion_matrix": {
        "true_negative": int(tn),
        "false_positive": int(fp),
        "false_negative": int(fn),
        "true_positive": int(tp),
    },
    "mean_inference_ms": float(np.mean(durations)),
}

metrics_path = evaluation_dir / "metrics.json"

metrics_path.write_text(
    json.dumps(metrics, indent=2)
)

print(json.dumps(metrics, indent=2))

from backend.app import create_app
from backend.extensions import db
from backend.models import Product, ModelProfile

app = create_app()

with app.app_context():

    sku = {
        "screw": "QV-SCR-001",
        "tile": "QV-TIL-001",
    }[category]

    product = Product.query.filter_by(sku=sku).one()

    profile = ModelProfile.query.filter_by(
        product_id=product.id,
        model_version=version,
    ).first()

    if profile is None:

        profile = ModelProfile(
            product_id=product.id,
            model_version=version,
        )

        db.session.add(profile)

    profile.checkpoint_path = str(
        checkpoint.relative_to(ROOT)
    )

    profile.calibration_path = str(
        calibration_path.relative_to(ROOT)
    )

    profile.evaluation_path = str(
        metrics_path.relative_to(ROOT)
    )

    profile.capture_guidelines = (
        "One product per image. Controlled lighting, "
        "background and orientation comparable to training data."
    )

    profile.status = "Not ready"

    db.session.commit()

print("Training, calibration and evaluation completed.")
print("Model registered. Review metrics before activation.")
