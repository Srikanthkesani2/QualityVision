
import sys
import json

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from backend.ai.inspection import InspectionEngine

DATASET = (
    ROOT / "data" / "dataset" / "bottle" / "test"
)

OUTPUT = ROOT / "artifacts" / "evaluation"

OUTPUT.mkdir(parents=True, exist_ok=True)

categories = [
    "good",
    "broken_large",
    "broken_small",
    "contamination",
]

print("=" * 50)
print("QUALITYVISION - FIRST PRODUCT INSPECTION")
print("=" * 50)

engine = InspectionEngine()

results = []

for category in categories:

    images = sorted(
        (DATASET / category).glob("*.png")
    )

    if not images:
        raise RuntimeError(
            f"No images found in {category}"
        )

    image_path = images[0]

    result = engine.inspect(image_path)

    result["dataset_category"] = category

    result["actual_label"] = (
        "Normal" if category == "good"
        else "Defective"
    )

    results.append(result)

    print("\n" + "-" * 50)
    print("Category:", category)
    print("Image:", image_path.name)
    print("Actual label:", result["actual_label"])
    print("AI result:", result["ai_status"])
    print("Anomaly score:", result["anomaly_score"])
    print("Threshold:", result["threshold"])
    print("Time (ms):", result["processing_time_ms"])
    print("Heatmap:", result["heatmap_image"])

output_file = OUTPUT / "first_inspections.json"

output_file.write_text(
    json.dumps(results, indent=2)
)

print("\nResults saved:", output_file)
print("INSPECTION TEST COMPLETED")
