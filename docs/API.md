# Local API

The API returns JSON unless the route serves an image or CSV. Errors include an `error` field. Invalid input normally returns 400, missing records 404, state conflicts 409 and oversized uploads 413.

| Method and route | Request and result |
| --- | --- |
| GET `/api/health` | SQLite and local artifact health |
| GET/POST `/api/suppliers` | List or create suppliers |
| GET/PATCH `/api/suppliers/<id>` | Read or edit one supplier |
| GET/POST `/api/products` | List or register a product with SKU, name and category |
| GET/PATCH `/api/products/<id>` | Read or update product metadata |
| POST `/api/products/<id>/references` | Multipart `files`, with accepted count and per-file errors |
| GET/POST `/api/products/<id>/training` | Reference count, model versions and job logs, or start CPU training |
| POST `/api/products/<id>/models/<model_id>/activate` | Validate and activate an installed version |
| GET/POST `/api/batches` | List or register a batch with supplier, product, quantity and manufacture date |
| GET `/api/batches/<id>` | Batch, discrepancies, delivery history and eligibility |
| PATCH `/api/batches/<id>/status` | `delivery_status`; receipt requires integer `actual_quantity` |
| GET `/api/batches/<id>/qr.png` | Printable PNG with the batch code |
| POST `/api/batches/qr/decode` | Multipart `image`, returns the matching batch |
| GET/POST `/api/inspection-sessions` | List sessions or upload multipart `batch_id`, `mode`, repeated `files`. Group grid uses `layout=grid`, `rows`, `columns` |
| GET `/api/inspection-sessions/<id>` | Item errors, evidence metadata, manual reviews and processing totals |
| POST `/api/inspection-sessions/<id>/advance` | JSON `item_id` for the next unprocessed item. A retried completed item does not create a duplicate observation |
| GET/POST `/api/inspections` | Filter saved observations or submit a legacy single-image multipart `image`, `batch_id` |
| GET `/api/inspections/<id>` | One inspection |
| PATCH `/api/inspections/<id>/decision` | `manual_decision`, `notes` |
| GET `/api/inspections/<id>/image/<kind>` | Evidence PNG from `original` or `heatmap` |
| GET `/api/reports/analytics` | Supplier rollups and recent daily product-level observations |
| GET `/api/reports/batch/<id>` | Batch totals, delivery, sessions and observations |
| GET `/api/reports/inspections.csv` | All observations with session ID, video timestamp and track when available |
| GET `/api/system/model?product=bottle` | Built-in model artifact and evaluation metadata |
| GET `/api/system/samples?product=bottle` | Available local samples for the selected built-in category |
| GET `/api/dashboard` | Operational and observation summary |

## Experimental general inspection

Send `inspection_mode=general` to `POST /api/inspection-sessions`. Omitting this field continues to select Specialized. General accepts the existing media fields, optional received `batch_id`, `object_description`, up to four multipart `references`, and `detector` (`ssdlite` or `grounding_dino`). It also accepts explicit fixed grid dimensions for group and video, and video `fps` between 0.25 and 2. A queued run returns HTTP 202 with separately scoped General IDs.

| Method and route under `/api/inspection-sessions/general` | Result |
| --- | --- |
| GET `/` | Recent general session summaries. Optional `batch_id` filter. |
| GET `/{id}` | Progress, ordered frames, object observations, evidence, provenance and review. |
| POST `/{id}/cancel` | Request cancellation after the current atomic operation. |
| POST `/{id}/resume` | Requeue a stopped or failed run. Previously saved work is retained. |
| PATCH `/{id}/observations/{item_id}` | Save a separate human `manual_decision` and `notes`. |
| GET `/{id}/evidence/{filename}` | Serve only evidence registered to the run. |
| GET `/{id}/report.json` | Download database-backed general results and evidence links. |

General rows are stored in new SQLite tables. Existing inspection IDs, historical results, checkpoint files and specialized endpoints are preserved. General counts are separate in the batch report. See the [experimental workflow and benchmark](GENERAL_INSPECTION.md).

## Receipt camera and quality evidence

Webcam stills use the existing session intake with multipart `mode=single` and `capture_source=webcam`. Specialized requests also require `confirm_model_match=true`. `GET /api/inspection-sessions/webcam` returns the currently pending camera session or null. The response's engine and ID determine whether to poll General or advance Specialized. A second pending camera still returns 409.

| Route under `/api/quality` | Contract |
| --- | --- |
| GET `/batches/{id}` | Evidence, receipt quantities, versioned policy, nullable coverage and advisory reasons |
| PUT `/batches/{id}/unit-evidence` | JSON `engine`, `observation_id`, `unit_code`. Empty code removes the association only. Positive assignment requires a terminal human review and receipt. |
| POST `/policies` | JSON `category`, `base_version`, `limits` for coverage, defect rate, discrepancy and confirmed-observation hold. Stale versions return 409. |
| GET `/suppliers` | Supplier/category cohorts with sample sizes and receipt-month trends |
| GET/POST `/batches/{id}/incidents` | List immutable snapshots or create one using `observations: [{engine,id}]` of manually rejected items |
| GET `/incidents/{id}.pdf` or `.csv` | Download the saved report with a numeric local filename |

General scores never become calibrated AI flags in these aggregates.
