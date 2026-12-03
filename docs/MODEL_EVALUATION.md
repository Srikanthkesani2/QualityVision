# AI Model Evaluation

## Model Configuration

- Model: PatchCore
- Version: patchcore-bottle-v1
- Backbone: ResNet-18
- Dataset: MVTec AD Bottle
- Execution device: CPU
- Independent test images: 83
- Anomaly threshold: 8.405560493469238

## Evaluation Results

| Metric | Result |
|--------|--------|
| Accuracy | 93.98% |
| Precision | 92.65% |
| Recall | 100% |
| F1 Score | 96.18% |
| Specificity | 75% |
| Image AUROC | 1.0000 |
| Pixel AUROC | 0.9764 |
| Average inference time | 37.34 ms |
| Median inference time | 35.36 ms |
| P95 inference time | 39.89 ms |

## Confusion Matrix

- True positives: 63
- True negatives: 15
- False positives: 5
- False negatives: 0

## Category Results

| Category | Correct | Total | Accuracy |
|----------|---------|-------|----------|
| Large damage | 20 | 20 | 100% |
| Small damage | 22 | 22 | 100% |
| Contamination | 21 | 21 | 100% |
| Normal | 15 | 20 | 75% |

## Interpretation

All defective images in the test set were detected.
Five normal images were incorrectly flagged.

The model has a conservative operating threshold,
with a false positive rate of 25% on normal test images.

## Limitations

- Results apply to the selected MVTec Bottle test set.
- Generalization to unseen industrial environments
  has not been established.
- Inference timing excludes the complete web workflow.
- Human review remains necessary.
- Test results must not be used to tune the threshold
  without a new independent evaluation.

## Reproducibility

Raw evaluation results:

artifacts/evaluation/metrics.json

Per-image predictions:

artifacts/evaluation/predictions.csv
