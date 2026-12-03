# QualityVision

### AI-Powered Industrial Quality Inspection & Product Traceability

![Status](https://img.shields.io/badge/Status-In%20Development-orange)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB)
![Flask](https://img.shields.io/badge/Backend-Flask-lightgrey)
![AI](https://img.shields.io/badge/AI-PatchCore-8B5CF6)
![Database](https://img.shields.io/badge/Database-SQLite-003B57)
![Execution](https://img.shields.io/badge/Execution-Local-16A34A)

## Overview

QualityVision is an AI-powered industrial quality inspection and product batch traceability platform designed to identify visual anomalies in product images, manage supplier records, track product batches and support human-reviewed quality decisions.

The system combines computer vision, machine learning, database management and an interactive web interface into a software-only solution that does not require dedicated industrial hardware.

## Problem Statement

Traditional product quality inspection often depends on manual observation, fragmented records and inconsistent inspection procedures.

QualityVision addresses these challenges through:

- Automated visual anomaly detection.
- Centralized supplier and batch records.
- Structured delivery tracking.
- Visual defect localization using anomaly heatmaps.
- Human-reviewed quality decisions.
- Inspection history and reporting.

## Core Features

| Module | Functionality |
|---|---|
| Supplier Management | Register, update and manage suppliers |
| Batch Management | Maintain unique product batch records |
| Delivery Tracking | Track dispatch, transit and receipt |
| AI Inspection | Detect visual anomalies in submitted images |
| Heatmap Visualization | Highlight regions with elevated anomaly scores |
| Manual Review | Accept, reject or retain inspections for review |
| Dashboard | Monitor quality and operational statistics |
| Reports | Generate batch reports and export inspection records |
| Model Information | Display calibration and evaluation results |

## System Architecture

```mermaid
flowchart TD
    A[React Frontend] --> B[Flask REST API]
    B --> C[Supplier and Batch Management]
    B --> D[AI Inspection Engine]
    B --> E[Reporting and Analytics]
    C --> F[(SQLite Database)]
    D --> G[PatchCore Model]
    G --> H[Anomaly Score and Heatmap]
    H --> F
    H --> I[Local Image Storage]
    E --> F
```

## Technology Stack

### Frontend — In Development

- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui
- Three.js
- React Three Fiber
- Motion
- Recharts

### Backend

- Python
- Flask
- Flask-SQLAlchemy
- Flask-CORS
- SQLite

### Artificial Intelligence

- PyTorch
- Anomalib
- PatchCore
- ResNet-18
- OpenCV
- NumPy
- Scikit-learn
- Pillow

## AI Methodology

QualityVision uses PatchCore, a visual anomaly detection approach that extracts features from normal product images and constructs a representative memory bank.

During inference, features from a submitted image are compared against the learned representation of normal products.

The system generates:

- Anomaly score.
- Spatial anomaly map.
- Visual heatmap.
- Threshold-based inspection status.

The implementation uses the Bottle category of the MVTec Anomaly Detection dataset.

Training, threshold calibration and independent evaluation are separated to reduce data leakage.

## Inspection Workflow

1. Register a supplier.
2. Register a product batch.
3. Update delivery status to Received.
4. Upload a product image or select a local sample.
5. Run AI anomaly detection.
6. Examine the anomaly score and heatmap.
7. Record a manual quality decision.
8. Store the inspection and generate reports.

## Project Structure

```text
QualityVision/
├── backend/
│   ├── ai/
│   ├── routes/
│   ├── services/
│   ├── tests/
│   ├── app.py
│   ├── config.py
│   ├── extensions.py
│   └── models.py
├── frontend/
├── artifacts/
│   ├── models/
│   └── evaluation/
├── data/
│   ├── dataset/
│   └── demo_images/
├── storage/
│   ├── uploads/
│   └── heatmaps/
├── instance/
├── scripts/
├── docs/
├── PROJECT_STATE.md
└── README.md
```

## Local Development

### Prerequisites

- Python 3.12
- Node.js and npm
- Git
- Compatible macOS, Linux or Windows environment

### Backend Setup

```bash
python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r backend/requirements-ai.txt
python -m pip install -r backend/requirements-web.txt
```

The trained model, calibration metadata and dataset must be prepared separately.

Start the backend:

```bash
HF_HUB_OFFLINE=1 python -m backend.app
```

Backend URL:

http://127.0.0.1:8000

Health endpoint:

http://127.0.0.1:8000/api/health

Frontend setup instructions will be added after frontend integration.

## API Reference

| Method | Endpoint |
|---|---|
| GET | /api/health |
| GET, POST | /api/suppliers |
| GET, PATCH | /api/suppliers/:id |
| GET, POST | /api/batches |
| GET | /api/batches/:id |
| PATCH | /api/batches/:id/status |
| GET, POST | /api/inspections |
| GET | /api/inspections/:id |
| PATCH | /api/inspections/:id/decision |
| GET | /api/dashboard |
| GET | /api/reports/batch/:id |
| GET | /api/reports/inspections.csv |
| GET | /api/system/model |
| GET | /api/system/samples |

## Dataset

MVTec Anomaly Detection Dataset — Bottle category.

Official dataset:

https://www.mvtec.com/company/research/datasets/mvtec-ad

Dataset usage is subject to its original license and non-commercial restrictions.

The dataset and trained model artifacts are not included in this repository.

## Evaluation

Evaluation metrics are generated by the model evaluation pipeline and stored locally in:

`artifacts/evaluation/metrics.json`

Performance claims will be documented after verification of the actual evaluation results.

## Limitations

- The AI model is developed for the Bottle dataset category.
- Performance on unrelated products has not been validated.
- Visual inspection does not detect every possible manufacturing defect.
- Anomaly scores are not confidence percentages.
- Supplier registration does not independently establish product authenticity.
- Inspection results apply to submitted images rather than an entire product batch.
- Human review remains necessary for quality decisions.

## Development Roadmap

- [x] Project architecture and environment setup
- [x] AI training pipeline implementation
- [x] Threshold calibration pipeline implementation
- [x] Model evaluation pipeline implementation
- [x] Database architecture
- [x] Supplier and batch API implementation
- [x] AI inspection API implementation
- [x] Dashboard and reporting API implementation
- [ ] Premium interactive frontend
- [ ] Full-stack integration
- [ ] End-to-end verification
- [ ] Performance optimization
- [ ] Backup and recovery workflow
- [ ] Final documentation and packaging

## Project Status

Active development — academic major project.

QualityVision aims to demonstrate a practical, locally executable approach to AI-assisted industrial quality inspection without requiring dedicated hardware or paid inference APIs.

---

**QualityVision — Inspect intelligently. Decide responsibly.**