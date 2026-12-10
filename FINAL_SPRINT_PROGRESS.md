# Final PPT sprint verification

Baseline `bc1baab6eefa1922ec45e7517b51b21ef3fd90c5` on `qualityvision-v21-general`. The original specialized and general model paths, receipts, evidence and inspection records remain supported. New quality policy, verified-unit links and NCR snapshots use additive SQLite tables. Webcam provenance adds two columns with an upload default.

| Scope | Verified in Linux Codex Cloud |
| --- | --- |
| Backend | 36 pytest tests passed and one skipped. The skip requires the original Bottle dataset, calibration and checkpoint. |
| Frontend | 26 Vitest tests, TypeScript and standalone production build passed. |
| Camera | Chromium used a mocked getUserMedia call returning a real Canvas MediaStream. Denial/retry, automatic capture after an empty reference, duplicate suppression, stop and navigation cleanup passed. The submitted still was genuinely scored through local WinCLIP. A separate webcam API still ran through a synthetic local PatchCore checkpoint. |
| Delivery and assessment | Browser tested Batch ID lookup, receipt quantity, optional batch association, one verified unit for two received, category analytics and NCR PDF/CSV downloads. Backend tests check repeated observations, null denominators, conflict handling and versioned policy. |
| Recorded evidence | Browser tested selection and seek to 2.00 seconds in a playable fixture WebM, with timestamped evidence, human review and JSON export. Existing specialized recorded-video and group-image workflows passed their production browser tests. |
| Data safety | A disposable copy of the v2.1 browser database passed backup, migration rehearsal, migration, integrity and foreign keys, and confirmed restore. The isolated final browser database also passed integrity and foreign keys. |

Camera fixtures are synthetic. They verify mechanics and privacy controls. Physical Mac hardware, browser-native permission/device handling, capture reliability on real lighting and backgrounds, M1 resources, and real Bottle/Screw/Tile checkpoints require local checks. No independently labeled smartphone product corpus became available in this sprint. The v2.1 general engine remains uncalibrated and uncertain. No defect accuracy or throughput claim was added.

## Repeat the browser checks

Start the disposable backend fixture and production frontend with the port-5000 build described in [v2 test setup](docs/TESTING.md). Point the backend to a verified local general model cache using `QV_GENERAL_MODELS`. From the repository root, with `QV_BROWSER_FIXTURE` and `QV_PLAYWRIGHT_MODULE` set as in that setup, run:

```bash
node scripts/browser_final.cjs
node scripts/browser_general.cjs
node scripts/browser_smoke.cjs
```

To additionally verify seeking a source video at a nonzero marker, make a browser-supported WebM from the disposable AVI fixture and pass it to the general smoke script.

```bash
ffmpeg -nostdin -v error -i "$QV_BROWSER_FIXTURE/video.avi" -c:v libvpx-vp9 -an "$QV_BROWSER_FIXTURE/timeline.webm"
QV_BROWSER_TIMELINE_FILE="$QV_BROWSER_FIXTURE/timeline.webm" node scripts/browser_general.cjs
```

The [Mac recovery and live-device checklist](docs/FINAL_LOCAL_WORKFLOW.md) documents the full operator path. [Presentation source](docs/FINAL_PPT_CONTENT.md) and [PowerPoint](docs/FINAL_QUALITY_VISION.pptx) are included. The PowerPoint archive was parsed and its nine slides and shape bounds were checked.
