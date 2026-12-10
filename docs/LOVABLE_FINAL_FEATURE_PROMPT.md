# Optional frontend-only Lovable handoff

Extend the existing QualityVision dark dashboard and preserve all existing routes. Keep webcam within Inspection Studio, with the current General and Specialized choices. Keep permissions, preview and frame sampling in the browser. Use the implemented local Flask API and do not add hosted data, remote streaming or demo predictions.

Use `POST /api/inspection-sessions` for one selected camera still. Send multipart `mode=single`, `capture_source=webcam`, `inspection_mode=general|specialized`, `files`, and optional received `batch_id` for General. Specialized also requires a received batch with an available model and `confirm_model_match=true`. Respect local-only API settings and `GET /api/inspection-sessions/webcam` pending status. Use the existing general polling and specialized advancement paths, limit browser capture to one active still, and stop camera tracks on exit. Offer the receipt-to-studio link and show a manual fallback. Do not infer defect status from the capture cue.

Use persisted `timestamp_ms`, evidence links and review status in the recorded-video timeline. Seek the source video when the browser supports it. Visually distinguish calibrated AI flags, general uncertainty and human-confirmed findings. Never turn an object box or uncertain response map into a confirmed defect marker.

In Reports, use `GET /api/quality/batches/{id}` for coverage and recommendation. Display null as “Not measurable.” Enter reliable physical identifiers for already-reviewed observations through `PUT /api/quality/batches/{id}/unit-evidence`. Category limits are versioned with `POST /api/quality/policies`, which includes the active `base_version`. Use `GET /api/quality/suppliers` to compare suppliers within a selected category and show explicit denominators and receipt-month trends.

Create an NCR by selecting manually rejected observations and posting their engine and ID to `POST /api/quality/batches/{id}/incidents`. List snapshots from the same path with GET and link the stored reports to `/api/quality/incidents/{id}.pdf` and `.csv`. Keep this interface advisory. Do not create an automatic acceptance action.
