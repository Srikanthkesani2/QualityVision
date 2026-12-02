
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "dataset" / "bottle"

folders = [
    "train/good",
    "test/good",
    "test/broken_large",
    "test/broken_small",
    "test/contamination",
    "ground_truth/broken_large",
    "ground_truth/broken_small",
    "ground_truth/contamination",
]

print("=" * 45)
print("QUALITYVISION - DATASET VERIFICATION")
print("=" * 45)

if not DATASET.is_dir():
    raise SystemExit(f"Dataset not found: {DATASET}")

total = 0
errors = []

for folder in folders:
    path = DATASET / folder
    images = sorted(path.glob("*.png"))

    print(f"{folder}: {len(images)} images")

    if not images:
        errors.append(f"Missing or empty folder: {folder}")

    for image_path in images:
        try:
            with Image.open(image_path) as image:
                image.verify()
        except Exception as error:
            errors.append(f"{image_path}: {error}")

    total += len(images)

print("-" * 45)
print(f"Total PNG files: {total}")

if errors:
    print("DATASET VERIFICATION FAILED")
    for error in errors:
        print(error)
    raise SystemExit(1)

print("DATASET VERIFICATION SUCCESSFUL")
print("=" * 45)
