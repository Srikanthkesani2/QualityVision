# Operator guide

1. Register a supplier and choose an existing catalogue product or register a new SKU.
2. Register a product-linked batch. Open its QR label in Delivery and print it. Upload a photo of the QR label to locate the batch. On mobile, the camera input can capture a QR photo when supported.
3. Mark the batch **In transit**, then enter and confirm the actual quantity received. The expected quantity stays unchanged. The timeline shows recorded stages and any discrepancy. Earlier databases may lack a transit timestamp or actual quantity.
4. Open **Inspect** and select a received batch with an available model. Choose a mode:
   - **Single image** accepts one PNG or JPEG and can use a local benchmark sample if installed.
   - **Bulk images** accepts up to 20 files. Use one product per image.
   - **Group photograph** detects separated objects against a uniform contrasting background. Use the fixed-slot grid if automatic extraction is unsuitable. Align one product to each grid slot. Crops are stored as evidence.
   - **Recorded video** uses up to 30 seconds, 1080p, and 32 MiB. Keep a stationary camera and plain background. The system samples about once per second with a 60-observation cap. It groups nearby detections into approximate tracks. Review crops by timestamp. Track IDs can change through occlusion, rapid movement or missed frames.
5. Review the input crop and heatmap. Rejecting any observation or accepting an AI-flagged observation requires notes. If the browser closes, reopen the saved session in Inspect and choose **Resume session**. Individual unreadable files and inference errors remain visible.
6. Use **Reports** to see supplier discrepancies and daily product trends. Select a batch for printable results and session summaries. Download CSV for item-level evidence metadata.

## Train a custom product

Open **Products**, register a SKU, then open **Reference images and training**. Upload up to 20 images per request. A product needs 30–80 distinct normalized PNG/JPEG images with a minimum side of 64 pixels. Submit only known-good products in consistent capture conditions. Exact duplicate normalized images are rejected. The operator must ensure normal labels, varied examples and independent physical specimens.

Train a local version, then monitor its logs. Training and inference are mutually exclusive while the CPU job is active. The current model remains available after a failed training job. A successful version replaces the active profile and retires the previous profile. Validate and activate a previous version if needed. A stopped or crashed job is reported as interrupted and can be restarted as a new version.

## Demonstration

Start the app offline after installation. Register a supplier and a product-linked batch, save and decode its QR label, and inspect a deliberate receipt discrepancy. If a compatible model is installed, run a single image and a group or video session, review an observation, and show the resulting batch report and CSV. Without model files, demonstrate the disabled inspection state and the requirements in the training panel. A synthetic training fixture demonstrates the workflow only and supplies no product accuracy evidence.
