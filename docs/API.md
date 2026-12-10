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
