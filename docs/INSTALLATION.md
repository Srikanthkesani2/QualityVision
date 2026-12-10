# Installation and offline operation

Use a local Git checkout, Python 3.12, a Node version supported by Vite (22.12+ or 24), and Bun. The Flask/SQLite runtime targets macOS and Linux. Run [the quick start](../README.md#quick-start) first. Keep the API and frontend on loopback. The development server is intended for one local operator and provides no remote account system.

## CPU inference and training dependencies

On Apple Silicon, from the repository root:

```bash
.venv/bin/python -m pip install -r backend/requirements-ai-lock.txt -r backend/requirements-web.txt
.venv/bin/python -m pip check
```

On Linux x86-64, select the official CPU-only wheels first:

```bash
.venv/bin/python -m pip install --no-deps --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' 'torchvision==0.29.2+cpu'
.venv/bin/python -m pip install -r backend/requirements-ai-lock.txt -r backend/requirements-web.txt
.venv/bin/python -m pip check
```

For built-in inference copy trusted local model pairs with matching versions:

| Product | Checkpoint | Calibration |
| --- | --- | --- |
| Bottle | `artifacts/models/patchcore_bottle_v1.pt` | `artifacts/models/threshold.json` |
| Screw | `artifacts/models/screw/patchcore_screw_v1.pt` | `artifacts/models/screw/threshold.json` |
| Tile | `artifacts/models/tile/patchcore_tile_v1.pt` | `artifacts/models/tile/threshold.json` |

If a previously registered profile is marked **Not ready**, open its product training panel and choose **Validate and activate**. The application can also use compatible custom checkpoints registered by local training. Optional licensed MVTec AD images go under `data/dataset/{bottle,screw,tile}` for the corresponding sample galleries. The dataset is distributed separately under its original terms.

### Cache pretrained weights for custom training

Run once while online. The application checks the full SHA-256 before training and never downloads weights during a job.

```bash
mkdir -p "${TORCH_HOME:-$HOME/.cache/torch}/hub/checkpoints"
curl -fL https://download.pytorch.org/models/resnet18-f37072fd.pth \
  -o "${TORCH_HOME:-$HOME/.cache/torch}/hub/checkpoints/resnet18-f37072fd.pth"
```

Alternatively, set `QV_RESNET18_WEIGHTS` to the absolute path of that verified local file before starting Flask. Expected SHA-256 is `f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec`.

After dependencies and any model files are installed, start the app with the commands in the README. Startup, QR decoding, inspections and training use local dependencies and files. Keep `HF_HUB_OFFLINE=1` and do not rerun package installation while offline. The browser app loads its included fonts and modules from Vite.

## Backup and restore

Stop Flask, wait for active training to finish, then use the commands below from the repository root. The default archive directory is `~/QualityVision_Backups`. Set `--directory /absolute/path` before the subcommand to choose another writable directory.

```bash
.venv/bin/python scripts/backup_local.py create
.venv/bin/python scripts/backup_local.py validate /absolute/path/qualityvision-backup.zip
.venv/bin/python scripts/backup_local.py restore /absolute/path/qualityvision-backup.zip --confirm-restore
```

The archive contains the SQLite database, uploaded images and prepared observations, heatmaps, model files, evaluation results, reference images and local training logs. Restore validates the manifest, file checksums, paths and SQLite integrity before touching live files. It makes a pre-restore backup and replaces the managed storage trees with their archive contents. Save external copies of archives that contain confidential data. Checksums detect accidental corruption and are not signatures.
