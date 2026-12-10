# Final local workflow and recovery

## Upgrade on Apple Silicon

Use native Apple Silicon Python 3.12 on macOS 15+, with Node and Bun installed. Review and preserve tracked work first. A normal Git switch protects conflicting untracked files. Add `--no-overwrite-ignore` when switching to protect ignored local files at tracked destinations as well. No reset, forced checkout, stash or clean command is required. Stop Flask and let training or queued inspections finish or cancel them before proceeding.

From the integrated project checkout, run the backup-first installer:

```bash
python3.12 -m scripts.install_migrate_local
```

The installer preserves untracked work, backs up the database and managed evidence/model directories, checks SQLite and model files, and rehearses the additive migration on a copy before applying it. An existing v2 database gets new quality tables and two webcam source columns with an `upload` default. Existing IDs, reviews, checkpoints, and evaluation artifacts retain their original meaning. An optional general cache outside the checkout stays in place and must be backed up separately if desired.

For General mode, keep the existing verified model cache or install it once as described in the [General Inspection guide](GENERAL_INSPECTION.md). Start the backend and frontend using the [local startup commands](INSTALLATION.md). Local Flask still uses `127.0.0.1:8000`.

If backout is needed, stop the services and copy the verified archive to a safe local destination. Previous application code can read the additive schema. To restore the precise pre-upgrade data, run the [confirmed local restore](INSTALLATION.md#backup-and-restore) against the saved archive. Restore makes a pre-restore backup before replacing managed data. Keep user source edits separate from these data archives.

## Camera permission and receipt workflow

1. Open `http://127.0.0.1:5173/delivery` in the Mac browser. Search the exact Batch ID or code and confirm its actual received quantity. Choose **Start live inspection**.
2. Use **General** for unfamiliar objects and **Specialized** only for the matching product and capture conditions. In Specialized webcam mode, explicitly confirm that the subject matches the trained product.
3. Click **Start camera** and approve the browser's prompt. The preview stays in the page. The browser cannot grant permission on receipt or start the camera on a closed page.
4. Keep the camera fixed and select **Set empty background** without the product in view. Present the product and wait for a sharp, stable foreground. Automatic capture starts after permission and this reference step. The cue uses a local brightness, blur and stability heuristic. It does not recognize a product.
5. Show the same scene again and check for duplicate suppression. Remove the object and test an empty or blurred scene. Use **Capture still** for a deliberate override. One frame may be pending at a time and each activation is capped at 20 submissions.
6. Stop the camera or navigate away and confirm that the browser's camera indicator turns off. Submitted General sessions continue locally. If a Specialized session is interrupted, reopen it from Saved sessions or use **Resume pending camera frame**. Test blocked permission, retry and camera disconnection separately.
7. Review the saved evidence. General mode remains uncertain. A PatchCore heatmap can react to background or wrong product category and should not be used to infer a defect on an unfamiliar product.

For real M1 validation, record macOS/browser versions, allow/deny/retry behaviour, track shutdown, lighting and capture conditions, actual frame counts and timings. Independent labeled product photos and video remain necessary for any quality-performance claim.

## Assess a batch and record nonconformance

Use **Reports** and select the batch. Assign unit IDs only after a human review and only when an operator can reliably identify the physical unit. Camera/video frames and repeated images are observations. Group and video evidence markers navigate to sampled records. General recordings also expose the source player where the browser supports its codec.

Coverage uses reviewed, distinct linked units divided by recorded actual receipt quantity. Contradictory or absent data stays unmeasurable. A rate among verified units does not estimate a factory's defect rate. Category policies are versioned. Default v0 limits are 80% minimum verified coverage, 5% maximum observed defect rate, zero receipt discrepancy tolerance, and hold at one human-confirmed defect observation. Change limits to an agreed local policy before operational use.

An NCR snapshots findings that are manually rejected at generation time, including recorded notes and local evidence links. Subsequent edits to reviews do not change the report. PDF exports embed up to eight available sets of thumbnails and list evidence references for every selected finding. CSV contains the same source metadata with spreadsheet formula escaping. No report automatically approves a batch.
