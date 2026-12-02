
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "dataset" / "bottle"
OUTPUT = ROOT / "artifacts" / "evaluation"

OUTPUT.mkdir(parents=True, exist_ok=True)

normal_images = sorted(
    (DATASET / "train" / "good").glob("*.png")
)

if len(normal_images) < 50:
    raise RuntimeError(
        "Insufficient normal training images."
    )

random.Random(42).shuffle(normal_images)

split_index = int(len(normal_images) * 0.8)

train_images = normal_images[:split_index]
calibration_images = normal_images[split_index:]

test_images = []

for path in sorted((DATASET / "test").rglob("*.png")):
    test_images.append({
        "path": str(path.relative_to(ROOT)),
        "label": int(path.parent.name != "good"),
        "category": path.parent.name,
    })

splits = {
    "seed": 42,
    "train": [
        str(p.relative_to(ROOT))
        for p in train_images
    ],
    "calibration": [
        str(p.relative_to(ROOT))
        for p in calibration_images
    ],
    "test": test_images,
}

output_file = OUTPUT / "dataset_splits.json"

output_file.write_text(
    json.dumps(splits, indent=2)
)

print("===== DATASET SPLITS =====")
print("Training:", len(train_images))
print("Calibration:", len(calibration_images))
print("Testing:", len(test_images))
print("Saved:", output_file)
print("DATASET SPLIT SUCCESSFUL")
