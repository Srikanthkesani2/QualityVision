
import json
import time
from pathlib import Path
from datetime import datetime, timezone

import numpy as np

from inference import QualityVisionAI

ROOT = Path(__file__).resolve().parents[2]

SPLITS_PATH = (
    ROOT / "artifacts" / "evaluation"
    / "dataset_splits.json"
)

OUTPUT_PATH = (
    ROOT / "artifacts" / "models"
    / "threshold.json"
)

print("=" * 50)
print("QUALITYVISION - THRESHOLD CALIBRATION")
print("=" * 50)

splits = json.loads(SPLITS_PATH.read_text())

calibration_images = splits["calibration"]

if not calibration_images:
    raise RuntimeError("Calibration dataset is empty.")

ai = QualityVisionAI()

scores = []
map_values = []
start = time.perf_counter()

for index, relative_path in enumerate(
    calibration_images, start=1
):

    result = ai.predict(ROOT / relative_path)

    score = result["anomaly_score"]
    scores.append(score)

    map_values.append(
        result["anomaly_map"].ravel()
    )

    print(
        f"Processed {index}/{len(calibration_images)}"
        f" | Score: {score:.6f}",
        flush=True,
    )

scores = np.asarray(scores, dtype=float)

threshold = float(np.percentile(scores, 95))

pixel_reference = float(
    np.percentile(np.concatenate(map_values), 99)
)

calibration_data = {
    "model_version": ai.model_version,
    "threshold": threshold,
    "pixel_reference": pixel_reference,
    "method": "normal_calibration_95th_percentile",
    "calibration_images": len(scores),
    "minimum_score": float(scores.min()),
    "maximum_score": float(scores.max()),
    "mean_score": float(scores.mean()),
    "median_score": float(np.median(scores)),
    "standard_deviation": float(scores.std()),
    "calibration_scores": scores.tolist(),
    "created_at": datetime.now(timezone.utc).isoformat(),
}

OUTPUT_PATH.write_text(
    json.dumps(calibration_data, indent=2)
)

elapsed = time.perf_counter() - start

print("\n===== CALIBRATION SUMMARY =====")
print("Images:", len(scores))
print(f"Minimum score: {scores.min():.6f}")
print(f"Maximum score: {scores.max():.6f}")
print(f"Mean score: {scores.mean():.6f}")
print(f"Anomaly threshold: {threshold:.6f}")
print(f"Pixel reference: {pixel_reference:.6f}")
print(f"Calibration time: {elapsed:.2f} seconds")
print("Saved:", OUTPUT_PATH)
print("THRESHOLD CALIBRATION SUCCESSFUL")
