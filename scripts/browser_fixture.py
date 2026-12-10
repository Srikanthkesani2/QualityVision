import os
from pathlib import Path
from uuid import uuid4
import cv2
import numpy as np
from PIL import Image
from backend.app import create_app
from backend.tests.test_sprint import png

root = Path(os.environ["QV_BROWSER_FIXTURE"]).resolve(strict=True)
if any(root.iterdir()):
    raise SystemExit("Use a new, empty temporary fixture directory")
weights = Path(os.environ["QV_TEST_WEIGHTS"]).resolve(strict=True)
token = uuid4().hex
(root / "browser-test.marker").write_text(token)
for i in range(32):
    (root / f"image-{i}.png").write_bytes(png(i).getvalue())
writer = cv2.VideoWriter(str(root / "video.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 5, (128, 96))
for i in range(12):
    writer.write(cv2.cvtColor(np.asarray(Image.open(png(i))), cv2.COLOR_RGB2BGR))
writer.release()
app = create_app({
    "SQLALCHEMY_DATABASE_URI": f"sqlite:///{root / 'test.db'}",
    "UPLOAD_FOLDER": root / "uploads",
    "HEATMAP_FOLDER": root / "heatmaps",
    "MODEL_FOLDER": root / "models",
    "REFERENCE_FOLDER": root / "references",
    "EVALUATION_FOLDER": root / "evaluation",
    "RESNET18_WEIGHTS": weights,
})
@app.get("/api/browser-test-fixture")
def browser_test_fixture():
    return {"token": token}


app.run(host="127.0.0.1", port=5000)
