# Quality Vision — AI-based Defect Detection with Batch Tracking

Major Project 2026–27 · B.Tech CSE-AIML

Use this replacement copy for the nine-slide academic presentation. Add approved institution and team details locally if required. The technical claims describe the implemented local project.

## Slide 1 — Title

- Quality Vision — AI-based Defect Detection with Batch Tracking
- Major Project 2026–27
- B.Tech CSE-AIML
- Local visual inspection, delivery traceability and evidence-based review

## Slide 2 — Abstract

- Search by Batch ID and view the supplier, expected and received quantities, and delivery history.
- Open live inspection after receipt. Grant browser camera permission, set an empty reference and present the product for automatic still capture.
- Run calibrated PatchCore for supported product models or experimental WinCLIP for general observations.
- Save stills, timestamps, scores, model-response maps and operator decisions under the batch.

## Slide 3 — Existing system

- Manual supplier and shipment records are commonly maintained separately from inspection evidence.
- Staff record dispatch, transit and receipt and examine questionable products by hand.
- Disconnected records make it harder to trace a finding back to a shipment and document the follow-up.

## Slide 4 — Proposed and implemented system

- Batch lookup → receipt confirmation → permitted live capture → local inspection → review and reporting.
- The webcam samples approximately once per second and filters blur, motion and near-duplicates. Manual stills remain available.
- Group photos and recorded clips retain candidate regions, sampled timestamps, crops and annotated evidence.
- The operator confirms defects and links reviewed evidence to reliable physical unit IDs before calculating verified coverage.

## Slide 5 — Advantages and scope

- Batch-based traceability connects receipts, observations, review decisions and evidence.
- Capture gates reduce repeated or visibly blurry stills in controlled scenes. Throughput improvement on the Mac has not been measured.
- Maps expose model responses. Object boxes, map colors and visible regions do not establish a verified defect location or whole-unit coverage.
- Category policy recommendations support a human decision. NCRs export manually confirmed findings to PDF and CSV.

## Slide 6 — Implemented technology stack

- Interface · React, TypeScript, Vite, Tailwind, shadcn components and Motion.
- Local service and data · Flask REST, SQLite, SQLAlchemy and filesystem evidence.
- Vision · PyTorch, Anomalib PatchCore/WinCLIP, OpenCLIP, OpenCV, SSDLite and optional Grounding DINO Tiny.
- Capture and reports · Browser getUserMedia, Canvas quality gates, ReportLab and CSV.
- Deployment · Local loopback and CPU inference after one-time package and model setup.

## Slide 7 — Conclusion and validation status

- Delivered Batch ID lookup, timestamped receipt, automatic browser stills, model-response maps, batch assessment and human-confirmed NCR export.
- Specialized model categories remain calibrated to their installed checkpoints and capture conditions.
- Experimental general scores stay uncertain without independent labeled smartphone tests.
- Cloud browser tests use a simulated camera stream. Real Mac permission, camera throughput and native performance still need hardware validation.

## Slide 8 — Research and implementation references

- Roth et al. · Towards Total Recall in Industrial Anomaly Detection · CVPR 2022 (PatchCore).
- Jeong et al. · WinCLIP: Zero-/Few-Shot Anomaly Classification and Segmentation · CVPR 2023.
- Liu et al. · Grounding DINO: Marrying DINO with Grounded Pre-Training for Open-Set Object Detection · ECCV 2024.
- Anomalib, OpenCLIP, TorchVision, OpenCV, MDN MediaDevices, Flask, SQLite and ReportLab project documentation.

## Slide 9 — Demonstration and close

- Confirm receipt on a demo batch, open live inspection and grant camera access.
- Set the empty background, present a known product and review a saved crop and map.
- Attach a reliably identified unit, inspect policy reasoning, and export a confirmed NCR when appropriate.
- Demonstrate on permitted local media. Keep benchmark results tied to their datasets.

## Speaker notes and citations

- Show the permissions and capture gate first. If the camera is unavailable, switch to the existing upload path and say so.
- A red response map from an unrelated PatchCore product can indicate an out-of-domain image. Switch to General for unfamiliar products and explain its uncertain state.
- Show the coverage denominator beside the measurement. If actual receipts or reviewed distinct units are unknown, show “Not measurable.”
- PatchCore and WinCLIP references. [PatchCore](https://openaccess.thecvf.com/content/CVPR2022/html/Roth_Towards_Total_Recall_in_Industrial_Anomaly_Detection_CVPR_2022_paper.html) · [WinCLIP](https://openaccess.thecvf.com/content/CVPR2023/html/Jeong_WinCLIP_Zero-Few-Shot_Anomaly_Classification_and_Segmentation_CVPR_2023_paper.html)
- Object detection and browser permissions. [Grounding DINO](https://github.com/IDEA-Research/GroundingDINO) · [TorchVision SSDLite](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html) · [MDN getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
- Local infrastructure. [Flask](https://flask.palletsprojects.com/) · [SQLite](https://www.sqlite.org/docs.html) · [ReportLab](https://docs.reportlab.com/)
