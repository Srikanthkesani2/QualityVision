
import csv
import json
import time

from pathlib import Path
from datetime import datetime, timezone

import numpy as np

from PIL import Image

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)

from inference import QualityVisionAI

ROOT = Path(__file__).resolve().parents[2]

EVALUATION_DIR = ROOT / "artifacts" / "evaluation"
MODEL_DIR = ROOT / "artifacts" / "models"

DATASET = ROOT / "data" / "dataset" / "bottle"

EVALUATION_DIR.mkdir(parents=True, exist_ok=True)

splits = json.loads(
    (EVALUATION_DIR / "dataset_splits.json").read_text()
)

calibration = json.loads(
    (MODEL_DIR / "threshold.json").read_text()
)

threshold = float(calibration["threshold"])

test_images = splits["test"]

if not test_images:
    raise RuntimeError("Test dataset is empty.")

ai = QualityVisionAI()

if calibration["model_version"] != ai.model_version:
    raise RuntimeError("Model version mismatch.")

# Prevent dataset leakage
train_paths = set(splits["train"])
calibration_paths = set(splits["calibration"])
test_paths = {item["path"] for item in test_images}

if (
    train_paths & calibration_paths
    or train_paths & test_paths
    or calibration_paths & test_paths
):
    raise RuntimeError("Dataset leakage detected.")

actual_labels = []
predicted_labels = []
anomaly_scores = []
inference_times = []

pixel_labels = []
pixel_scores = []

results = []

print("=" * 55)
print("QUALITYVISION - MODEL EVALUATION")
print("=" * 55)

print("Model:", ai.model_version)
print("Test images:", len(test_images))
print("Threshold:", threshold)

# Warm-up inference, excluded from timing
ai.predict(ROOT / splits["calibration"][0])

for index, item in enumerate(test_images, start=1):

    image_path = ROOT / item["path"]
    actual = int(item["label"])
    category = item["category"]

    start = time.perf_counter()

    prediction = ai.predict(image_path)

    elapsed_ms = (
        time.perf_counter() - start
    ) * 1000

    score = prediction["anomaly_score"]
    predicted = int(score > threshold)

    anomaly_map = prediction["anomaly_map"]

    actual_labels.append(actual)
    predicted_labels.append(predicted)
    anomaly_scores.append(score)
    inference_times.append(elapsed_ms)

    # Ground-truth segmentation masks
    height, width = anomaly_map.shape

    if actual == 0:

        mask = np.zeros(
            (height, width),
            dtype=np.uint8,
        )

    else:

        mask_path = (
            DATASET
            / "ground_truth"
            / category
            / f"{image_path.stem}_mask.png"
        )

        if not mask_path.exists():
            raise FileNotFoundError(mask_path)

        with Image.open(mask_path) as image:
            mask = np.asarray(
                image.convert("L").resize(
                    (width, height),
                    Image.Resampling.NEAREST,
                )
            )

        mask = (mask > 0).astype(np.uint8)

    pixel_labels.append(mask.ravel())
    pixel_scores.append(anomaly_map.ravel())

    correct = actual == predicted

    results.append({
        "image": item["path"],
        "category": category,
        "actual_label": actual,
        "predicted_label": predicted,
        "anomaly_score": score,
        "threshold": threshold,
        "correct": correct,
        "inference_time_ms": elapsed_ms,
    })

    print(
        f"{index}/{len(test_images)}"
        f" | {category}"
        f" | Score: {score:.4f}"
        f" | {'CORRECT' if correct else 'INCORRECT'}",
        flush=True,
    )

tn, fp, fn, tp = confusion_matrix(
    actual_labels,
    predicted_labels,
    labels=[0, 1],
).ravel()

category_results = {}

for category in sorted(
    {item["category"] for item in results}
):

    subset = [
        item for item in results
        if item["category"] == category
    ]

    correct_count = sum(
        item["correct"] for item in subset
    )

    category_results[category] = {
        "total": len(subset),
        "correct": correct_count,
        "incorrect": len(subset) - correct_count,
        "accuracy": correct_count / len(subset),
    }

metrics = {
    "model_version": ai.model_version,
    "dataset": "MVTec AD Bottle",
    "device": "CPU",
    "test_images": len(test_images),
    "threshold": threshold,

    "accuracy": float(
        accuracy_score(
            actual_labels, predicted_labels
        )
    ),

    "precision": float(
        precision_score(
            actual_labels,
            predicted_labels,
            zero_division=0,
        )
    ),

    "recall": float(
        recall_score(
            actual_labels,
            predicted_labels,
            zero_division=0,
        )
    ),

    "f1_score": float(
        f1_score(
            actual_labels,
            predicted_labels,
            zero_division=0,
        )
    ),

    "specificity": float(
        tn / (tn + fp)
    ) if tn + fp else 0.0,

    "image_auroc": float(
        roc_auc_score(
            actual_labels,
            anomaly_scores,
        )
    ),

    "pixel_auroc": float(
        roc_auc_score(
            np.concatenate(pixel_labels),
            np.concatenate(pixel_scores),
        )
    ),

    "confusion_matrix": {
        "true_negative": int(tn),
        "false_positive": int(fp),
        "false_negative": int(fn),
        "true_positive": int(tp),
    },

    "inference_time_ms": {
        "mean": float(np.mean(inference_times)),
        "median": float(np.median(inference_times)),
        "minimum": float(np.min(inference_times)),
        "maximum": float(np.max(inference_times)),
        "p95": float(
            np.percentile(inference_times, 95)
        ),
    },

    "category_results": category_results,

    "evaluated_at": datetime.now(
        timezone.utc
    ).isoformat(),
}

metrics_path = EVALUATION_DIR / "metrics.json"

metrics_path.write_text(
    json.dumps(metrics, indent=2)
)

csv_path = EVALUATION_DIR / "predictions.csv"

with csv_path.open("w", newline="") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=list(results[0].keys()),
    )

    writer.writeheader()
    writer.writerows(results)

print("\n===== EVALUATION RESULTS =====")

for key in [
    "accuracy",
    "precision",
    "recall",
    "f1_score",
    "specificity",
    "image_auroc",
    "pixel_auroc",
]:
    print(f"{key}: {metrics[key] * 100:.2f}%")

print("\n===== CONFUSION MATRIX =====")
print("True negatives:", tn)
print("False positives:", fp)
print("False negatives:", fn)
print("True positives:", tp)

print("\n===== CATEGORY PERFORMANCE =====")

for category, values in category_results.items():

    print(
        f"{category}: "
        f"{values['correct']}/{values['total']}"
    )

print("\n===== INFERENCE PERFORMANCE =====")

print(
    "Mean inference time:",
    f"{np.mean(inference_times):.2f} ms"
)

print(
    "P95 inference time:",
    f"{np.percentile(inference_times, 95):.2f} ms"
)

print("\nMetrics saved:", metrics_path)
print("Predictions saved:", csv_path)

print("\nMODEL EVALUATION COMPLETED")
