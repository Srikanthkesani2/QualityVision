# QualityVision 2.0

QualityVision is a local industrial quality inspection and batch traceability application. Register suppliers and products, track receipt quantities, and review image or video observations with product-specific PatchCore models.

| Workflow | What it provides |
| --- | --- |
| Products | Local catalogue, normal reference images, CPU training and versioned models |
| Delivery | Product-linked batches, printable QR labels, QR image lookup, stage history and receipt discrepancies |
| Inspection Studio | Single image, bulk images, group photographs and recorded video, with resumable per-item processing |
| Reporting | Supplier and daily product statistics, AI alerts, manual decisions, batch print reports and CSV export |
| Backup | Local archive creation, SHA-256 validation, SQLite integrity checks and confirmed restore |

## Quick start

Use Python 3.12, Node.js 22.12+ or 24, and Bun. Run commands from the repository root unless stated otherwise.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-web.txt -c backend/requirements-lock.txt
cd frontend
bun install --frozen-lockfile
```

In one terminal from the repository root:

```bash
HF_HUB_OFFLINE=1 .venv/bin/python -m flask --app backend.app run --host 127.0.0.1 --port 8000
```

In another terminal from the repository root:

```bash
cd frontend
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. The web workflows work with the web dependencies. Follow the installation guide to add the CPU AI dependencies, install product checkpoints and cache the official ResNet-18 weights for initial or offline training.

- [Installation, offline startup and backup](docs/INSTALLATION.md)
- [Operator guide and demonstration](docs/USER_GUIDE.md)
- [Architecture and database schema](docs/ARCHITECTURE.md)
- [HTTP API](docs/API.md)
- [AI evaluation and scope](docs/MODEL_EVALUATION.md)
- [Sprint verification](docs/TESTING.md)

AI flags are anomaly observations. Manual decisions are recorded separately. An observation can represent the same product as another image or video frame. QualityVision does not infer manufacturing defect rates or lot coverage from these records.

QualityVision 2.1 adds [experimental general inspection](docs/GENERAL_INSPECTION.md) alongside the specialized workflow. General model scores remain uncalibrated and require human review.

The final academic scope adds [local webcam intake, batch policy and NCR export](docs/FINAL_LOCAL_WORKFLOW.md). The [nine-slide presentation copy](docs/FINAL_PPT_CONTENT.md) documents the implemented stack and validation limits.
