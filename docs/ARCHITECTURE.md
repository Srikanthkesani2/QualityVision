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
| Flask Backend | 8000 |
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

The current AI model is developed for
bottle images. General industrial
deployment requires additional validation.
