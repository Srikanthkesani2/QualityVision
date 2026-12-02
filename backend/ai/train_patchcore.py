
import json
import time
from pathlib import Path

import torch
from PIL import Image
from torchvision import transforms
from anomalib.models import Patchcore

ROOT = Path(__file__).resolve().parents[2]

SPLITS_FILE = (
    ROOT / "artifacts" / "evaluation"
    / "dataset_splits.json"
)

MODEL_DIR = ROOT / "artifacts" / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = MODEL_DIR / "patchcore_bottle_v1.pt"

torch.manual_seed(42)
torch.set_num_threads(4)

IMAGE_SIZE = 224
CORESET_RATIO = 0.01

transform = transforms.Compose([
    transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    ),
])

if not SPLITS_FILE.exists():
    raise FileNotFoundError(
        "Run scripts/prepare_splits.py first."
    )

splits = json.loads(SPLITS_FILE.read_text())
training_images = splits["train"]

print("=" * 50)
print("QUALITYVISION - PATCHCORE TRAINING")
print("=" * 50)

print("Device: CPU")
print("Backbone: ResNet-18")
print("Training images:", len(training_images))
print("Image size:", IMAGE_SIZE)
print("Coreset ratio:", CORESET_RATIO)

start = time.perf_counter()

wrapper = Patchcore(
    backbone="resnet18",
    layers=["layer2", "layer3"],
    pre_trained=True,
    coreset_sampling_ratio=CORESET_RATIO,
    num_neighbors=9,
)

model = wrapper.model.to("cpu")
model.train()

print("\nExtracting normal image features...")

with torch.no_grad():
    for index, relative_path in enumerate(
        training_images, start=1
    ):
        image_path = ROOT / relative_path

        with Image.open(image_path) as image:
            tensor = transform(
                image.convert("RGB")
            ).unsqueeze(0)

        embedding = model(tensor)

        if not isinstance(embedding, torch.Tensor):
            raise TypeError(
                "Unexpected PatchCore training output. "
                "Check installed Anomalib API."
            )


        if index % 10 == 0 or index == len(training_images):
            print(
                f"Processed {index}/"
                f"{len(training_images)} images",
                flush=True,
            )
print("\nChecking stored embeddings...")

total_embeddings = sum(
    item.shape[0] for item in model.embedding_store
)

print("Total stored embeddings:", total_embeddings)
print("\nConstructing PatchCore memory bank...")
print("This step may take several minutes.", flush=True)

model.subsample_embedding(
    sampling_ratio=CORESET_RATIO
)

model.eval()

print(
    "Memory bank shape:",
    tuple(model.memory_bank.shape)
)

elapsed = time.perf_counter() - start

checkpoint = {
    "model_state_dict": model.state_dict(),
    "backbone": "resnet18",
    "layers": ["layer2", "layer3"],
    "image_size": IMAGE_SIZE,
    "coreset_ratio": CORESET_RATIO,
    "num_neighbors": 9,
    "training_images": len(training_images),
    "training_seconds": elapsed,
    "model_version": "patchcore-bottle-v1",
}

torch.save(checkpoint, MODEL_PATH)

size_mb = MODEL_PATH.stat().st_size / (1024 ** 2)

print("\n===== TRAINING SUMMARY =====")
print(f"Training time: {elapsed:.2f} seconds")
print(f"Model size: {size_mb:.2f} MB")
print("Model saved:", MODEL_PATH)
print("PATCHCORE TRAINING SUCCESSFUL")
