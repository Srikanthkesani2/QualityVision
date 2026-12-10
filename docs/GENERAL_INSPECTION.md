# Experimental general inspection

General mode accepts an independent inspection or an optional **received** batch. A product-specific PatchCore profile is not required. Keep using Specialized mode for the existing calibrated workflows. General observations use their own SQLite tables, history, review, and JSON export. Batch reports include them in a separate section.

## Apple Silicon setup

Stop the local backend if the backup-first v2 installer is needed. With native Python 3.12, macOS 15+, 8 GiB RAM, Node and Bun:

```bash
bash scripts/setup_general_mac.sh
```

Append `--grounding-dino` to install the optional open-vocabulary detector. The default setup verifies two official SHA-256-pinned weights. The optional installer downloads safetensors and model/tokenizer configuration from the Hugging Face distribution and records its immutable revision. Setup prints the path to a local CPU smoke report. Model weights are stored in `artifacts/models/general` unless `QV_GENERAL_MODELS` is set. Use a private filesystem location for your images and model cache.

Once setup succeeds, stop using the network for inference. Start the normal backend with `HF_HUB_OFFLINE=1 .venv-qualityvision-v2/bin/python -m backend.app` and the frontend as in the [installation guide](INSTALLATION.md). The application explicitly loads local model files. The benchmark disables outbound Python socket connections. The setup command may be rerun to check cached downloads, but package installation can still require network access.

## Operating limits

- Single and bulk modes apply WinCLIP to the whole submitted image. Upload at most 20 images and 4 optional normal references per request. References should depict the same object class in comparable captures.
- Group and video can use SSDLite's COCO categories or optional Grounding DINO Tiny with a specific noun description. SSDLite filters its existing categories with the description. Generic detection cannot reliably find unfamiliar mechanisms, materials, overlapping items, or small objects. The detector retains at most eight boxes in a frame. Choose a fixed-slot grid as a manual fallback. Grid boxes are stored as manual, with no detector confidence.
- Recorded video accepts MP4, MOV, AVI, or WebM, up to 20 seconds and 1920×1080. The upload ceiling is 32 MiB including references. Sampling defaults to 1 fps, accepts 0.25–2 fps, and is capped at 20 frame observations. At most 60 regions in one session are scored. The worker seeks frames incrementally, writes evidence to disk, and uses a single compute lock to prevent overlap with heavy v2 inference or training. It releases the detector before loading WinCLIP. Keep one Flask process. The documented backend command starts recovery of saved jobs on server startup. With a separate Flask launcher, recovery starts on the first API request. Cancellation takes effect after current atomic work. Resume does not recompute completed scores.
- Each observation can include an original upload, normalized analysis frame, candidate region coordinates, crop, raw float map, fixed-scale PNG map, and projected colored overlay. Boxes locate objects or grid slots. The overlay shows model responses within inspected regions. Neither is a verified defect boundary. Hidden and occluded surfaces are outside the inspected evidence.
- Valid general scores remain **uncertain**. Missing models, failed scoring and nondetection produce **unsupported** where applicable. The JSON threshold is null. WinCLIP scores and detector confidence have separate fields, and neither measures defect probability. Human-confirmed defects require a human review with written evidence. Counts are per observation, not per unique physical product.

## Local validation gate

Use a private manifest with labeled smartphone photos of normal and damaged units, varied materials, lighting and backgrounds, and views of small, overlapping or partially visible objects. Include short recorded clips with independently annotated timestamps. Keep normal references and calibration images independent from evaluation, preferably by physical unit, capture session and background. Preregister any evaluation-only score and map thresholds on separate data. Review misses, false alerts and map localization at the individual sample level. Stratify findings by physical unit and conditions before deciding whether the application is suitable for any particular use.

```bash
HF_HUB_OFFLINE=1 .venv-qualityvision-v2/bin/python -m scripts.benchmark_general_real \
  --manifest /path/to/private/manifest.json \
  --engine winclip --model-dir artifacts/models/general --output /path/to/new/winclip-report
```

Repeat on the same detection manifest using `--engine ssdlite` and `--engine grounding_dino`, with separate new output directories. Run each candidate in a fresh process for comparable peak RSS. The benchmark reports elapsed CPU wall time, process peak RSS, aggregate detector precision and recall at label-matched IoU ≥ 0.5, and per-sample observations. Add `--score-threshold` to count binary anomaly false alerts and misses for evaluation only. Add `--map-threshold` to measure response-mask IoU against rectangular damage annotations. This proxy includes background inside the boxes. These optional thresholds never change production triage. Synthetic or public demo samples are not industrial validation.

The manifest root must contain all referenced media. Each sample has exactly one `image` or `video` path. For video add `timestamp_ms`. Use `kind` equal to `smartphone_photo`, `smartphone_video`, `public_demo_photo`, or `synthetic`. Document the `source`, `material`, `lighting` and `background` for nonsynthetic samples. Add optional `prompt` and `normal_references`. WinCLIP real cases need `anomaly` equal to `normal` or `damaged`, and may provide `damage_boxes`. Detector cases need an `objects` array of `{"label":"…","box":[x1,y1,x2,y2]}` using normalized xyxy coordinates. An empty objects list is an explicitly labeled negative. Use exact label names in the detector comparison because synonyms are not automatically harmonized.

## Model provenance

- WinCLIP implementation comes from Anomalib (Apache-2.0). OpenCLIP source uses an MIT-style license. The checkpoint is the official OpenCLIP ViT-B-16-plus-240 LAION-400M e31 release. The release identifies training data, and source-code licensing does not certify the underlying training-image rights. [Anomalib license](https://github.com/open-edge-platform/anomalib/blob/main/LICENSE) · [OpenCLIP license](https://github.com/mlfoundations/open_clip/blob/main/LICENSE) · [OpenCLIP weights release](https://github.com/mlfoundations/open_clip/releases/tag/v0.2-weights)
- SSDLite uses TorchVision's MobileNet V3 Large COCO V1 weights. TorchVision code uses BSD-3-Clause. COCO images have separate terms. [TorchVision license](https://github.com/pytorch/vision/blob/main/LICENSE) · [SSDLite model and weights documentation](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
- Grounding DINO source uses Apache-2.0. The optional setup uses the official organization distribution with a recorded revision and safetensors. The original release checkpoint was fetched separately in Cloud for feasibility testing. Review the distribution's model terms before any redistribution of weights. [Grounding DINO license](https://github.com/IDEA-Research/GroundingDINO/blob/main/LICENSE) · [Original release](https://github.com/IDEA-Research/GroundingDINO/releases/tag/v0.1.0-alpha) · [Model distribution](https://huggingface.co/IDEA-Research/grounding-dino-tiny)
