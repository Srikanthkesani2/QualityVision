
import time
import inspect
from pathlib import Path

import torch
import torchvision
import anomalib

from PIL import Image
from anomalib.models import Patchcore

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "data" / "dataset" / "bottle"

torch.set_num_threads(4)

print("=" * 50)
print("QUALITYVISION - PATCHCORE SMOKE TEST")
print("=" * 50)

print("PyTorch:", torch.__version__)
print("Torchvision:", torchvision.__version__)
print("Anomalib:", anomalib.__version__)
print("Device: CPU")

# Verify dataset
images = sorted((DATASET / "train" / "good").glob("*.png"))

if not images:
    raise RuntimeError("Normal training images not found.")

print("Training images found:", len(images))

with Image.open(images[0]) as image:
    print("Sample image size:", image.size)

# Inspect installed PatchCore API
print("\nPatchCore constructor:")
print(inspect.signature(Patchcore))

# Initialize actual PatchCore model
print("\nInitializing PatchCore...")
start = time.perf_counter()

model = Patchcore(
    backbone="resnet18",
    layers=["layer2", "layer3"],
    pre_trained=True,
    coreset_sampling_ratio=0.01,
    num_neighbors=9,
)

model = model.to("cpu")
model.eval()

elapsed = time.perf_counter() - start

print("Model initialization: SUCCESS")
print(f"Initialization time: {elapsed:.2f} seconds")

# Test real feature extraction
transform = torchvision.transforms.Compose([
    torchvision.transforms.Resize((224, 224)),
    torchvision.transforms.ToTensor(),
    torchvision.transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    ),
])

with Image.open(images[0]) as image:
    tensor = transform(image.convert("RGB")).unsqueeze(0)

print("\nInput tensor shape:", tuple(tensor.shape))

start = time.perf_counter()

with torch.inference_mode():
    features = model.model.feature_extractor(tensor)

elapsed = time.perf_counter() - start

for layer, feature in features.items():
    print(f"{layer}: {tuple(feature.shape)}")

print(f"Feature extraction time: {elapsed:.3f} seconds")

print("\nPATCHCORE SMOKE TEST PASSED")
print("=" * 50)
