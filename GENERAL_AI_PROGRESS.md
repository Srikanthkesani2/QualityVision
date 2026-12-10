# QualityVision 2.1 general inspection delivery

The branch starts at `6a87cb3d2c6a08cbd20ef018fcb293601711889d` on `qualityvision-v2-sprint`. Existing SQLite inspection, profile and session tables retain their v2 schema. Three new general tables store independent jobs, frame evidence and provisional observations. The specialized endpoint path and calibrated decisions remain available.

## Feasibility evidence

Peak RSS is the Linux process high-water mark, including imported libraries and model loading. Means below apply only to the indicated samples. The zero-shot and few-shot smoke used synthetic image data. Detector examples were the two annotated TorchVision gallery assets (person and dog), not smartphone product test cases. The gallery COCO-format bounding boxes were used without training or changing detector thresholds.

| Candidate and sample set | Samples | Inference wall time | Peak RSS | Observed outcome |
| --- | ---: | ---: | ---: | --- |
| WinCLIP zero-shot, synthetic | 1 | 3,590 ms | 2,187 MiB | Actual raw score and 240×240 map; no accuracy result |
| WinCLIP one reference, synthetic | 1 | 2,902 ms | 2,195 MiB | Actual raw score and map; no independent accuracy result |
| WinCLIP four references, synthetic | 1 | 7,945 ms | 2,223 MiB | Actual raw score and map; no independent accuracy result |
| SSDLite COCO V1, public annotated gallery photos | 2 | 50 ms mean | 403 MiB | 2 label-matched true positives, 0 false positives, 0 misses at IoU ≥ 0.5 |
| Grounding DINO Tiny, same gallery photos | 2 | 4,295 ms mean | 1,600 MiB | 2 label-matched true positives, 0 false positives, 0 misses at IoU ≥ 0.5 |

SSDLite was selected as the resource-conscious default. Its categories are limited to COCO. Grounding DINO remains an optional alternative for specific descriptions. The tiny comparison cannot establish relative accuracy on overlapping items, small parts or previously unseen products. A separate synthetic SSDLite run produced zero bottle boxes, which was handled as a legitimate nondetection.

Cloud could fetch the official original Grounding DINO weights from GitHub but could not reach the Hugging Face snapshot endpoint. The Cloud trial used the upstream Transformers conversion mapping, the original checkpoint, and the official MediaPipe MobileBERT vocabulary artifact with standard checked BERT token IDs. The converted checkpoint loaded in Transformers 5.27.0 with zero missing and mismatched keys. The Mac setup obtains the published converted safetensors snapshot and records its revision. The original Cloud download SHA-256 was `3b3ca2563c77c69f651d7bd133e97139c186df06231157a64c507099c52bc799`. [Official weights](https://github.com/IDEA-Research/GroundingDINO/releases/tag/v0.1.0-alpha) · [Upstream converter](https://github.com/huggingface/transformers/blob/main/src/transformers/models/grounding_dino/convert_grounding_dino_to_hf.py) · [Tokenizer source](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/testdata/text/mobilebert_vocab.txt) · [Gallery annotations](https://github.com/pytorch/vision/tree/main/gallery/assets/coco)

OpenCLIP and TorchVision weights were downloaded from their official release URLs and verified against the full SHA-256 values in the application. Inference was tested with outbound Python sockets disabled in the benchmarking process. See the [general inspection guide](docs/GENERAL_INSPECTION.md) for source and weight provenance.

## Acceptance status

| Area | Status |
| --- | --- |
| Local offline model loading, scores and maps | Verified in Linux Cloud with downloaded checkpoints |
| Two detector candidates and region coordinate contract | Verified on public demo photographs and fixtures |
| General image/media workflow, background queue, handling of missing models and corrupt media, resume and persistence | Exercised in automated tests |
| Independent smartphone normal/damaged classification, defect localization and industrial recorded-video performance | Unverified. No independently labeled product corpus was available. There is no false-alert or missed-damage estimate. |
| M1 8 GB, MPS and native Mac latency/memory | Not measured. The shipped path uses CPU and has a one-command local preflight. |
| Existing real Bottle, Screw and Tile assets | Unavailable in Cloud. v2 regression exercises isolated and synthetic checkpoints. |

General mode remains experimental. Categories or scores cannot imply a passed industrial validation gate. Operators can rerun the same benchmark on a private annotated manifest. See the [validation guide](docs/GENERAL_INSPECTION.md).

## Release verification

- Backend pytest finished with 30 passed and one skipped. The skip requires the original Bottle benchmark dataset, calibration, and checkpoint. The run included the existing genuine synthetic custom PatchCore training and inference test.
- Frontend Vitest finished with 23 passed. TypeScript and the standalone frontend production build passed.
- Live general API checks scored a single image and a valid bulk image with WinCLIP, preserved an invalid bulk input as unsupported, and passed an original JPEG through Grounding DINO localization and WinCLIP crop scoring with projected evidence.
- Production Chromium completed a sampled video after navigating away from the submitting screen. It loaded the persisted evidence on mobile, saved a distinct human review, and downloaded a JSON report. The existing production v2 browser test also passed product registration, synthetic local CPU training, QR and receipt, all four specialized modes, review, CSV and printable reports.
- SQLite integrity and foreign-key checks passed on the isolated browser database. The normal backend entry point starts the worker before opening the configured loopback port.
