# QualityVision Architecture

## Architecture Principles

- Software-only implementation
- Local-first execution
- No paid inference APIs
- Modular frontend and backend
- Persistent SQLite database
- Human-reviewed AI decisions

## Application Layers

### Presentation Layer

React, TypeScript, Vite, Tailwind CSS,
Three.js and Motion.

The frontend communicates with Flask
through REST API endpoints.

### Application Layer

Flask manages suppliers, batches,
delivery tracking, inspections,
reports and analytics.

### Intelligence Layer

PatchCore with a ResNet-18 backbone
performs visual anomaly detection.

The model produces an anomaly score
and a spatial anomaly map.

### Persistence Layer

SQLite stores structured application
records.

Local storage contains uploaded images,
generated heatmaps and model artifacts.

## Local Services

| Service | Port |
|---------|------|
| Flask Backend | 5000 with the documented startup command |
| Vite Frontend | 5173 |

## Data Flow

1. User submits an image.
2. Backend validates the image and batch.
3. AI engine processes the image.
4. Anomaly score is compared to the threshold.
5. Heatmap is generated.
6. Inspection is saved in SQLite.
7. Frontend displays the result.
8. User records a manual decision.

## Current Scope

Single-machine academic application.
No external hardware, GPS tracking,
cloud database or production authentication.

## Security Considerations

- Validate uploaded image formats.
- Limit upload size and resolution.
- Generate unique storage filenames.
- Enforce database relationships.
- Restrict local development CORS origins.
- Do not commit databases or model weights.

## Known Limitations

Built-in models are scoped to their corresponding MVTec AD categories and capture conditions. General industrial deployment requires independent validation.

## QualityVision 2.0 local workflows

Vite serves the React operator console. The browser calls Flask over loopback. Flask stores records in SQLite and streams media from local storage. PatchCore inference and the background custom-training worker share an exclusive compute lock. A session advances one observation per API call and commits its inspection and queue position in one database transaction. The supported setup uses one Flask process.

### Database schema

| Table | Important fields and relationships |
| --- | --- |
| `suppliers` | Unique supplier code, name, contact and status |
| `products` | Unique SKU, category, description and status |
| `model_profiles` | Product FK, unique product/version pair, checkpoint, calibration, optional evaluation and state |
| `batches` | Unique batch code, supplier FK, nullable legacy product FK, expected quantity and delivery state |
| `delivery_events` | Batch FK, unique batch/stage, timestamp and nullable measured receipt quantity |
| `inspection_sessions` | Batch FK, pinned model profile FK, mode and creation time |
| `inspection_session_items` | Session FK, stored observation, optional video timestamp and track, error or unique inspection FK |
| `inspections` | Batch FK, evidence filenames, score, threshold, version, AI flag and manual decision |
| `training_jobs` | Product FK, unique work token, version and persisted status |

Startup creates missing tables and adds the nullable `batches.product_id` column to older databases. Bottle aliases from existing batches are linked to the built-in Bottle SKU where the link is absent. Manual receipt quantities are never inferred from legacy records. Existing evaluations stay associated with their own model versions.

Group regions come from foreground separation against sampled background colour or a user-selected grid. Recorded video only stores bounded observations with approximate temporal association. Analytics aggregate those observations and review decisions separately from delivery quantities.
