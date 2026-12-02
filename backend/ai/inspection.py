
import json
import time
import uuid

from pathlib import Path

from .inference import QualityVisionAI
from .heatmap import generate_heatmap

ROOT = Path(__file__).resolve().parents[2]

THRESHOLD_PATH = (
    ROOT / "artifacts" / "models" / "threshold.json"
)

HEATMAP_DIR = ROOT / "storage" / "heatmaps"


class InspectionEngine:

    def __init__(self):

        self.ai = QualityVisionAI()

        calibration = json.loads(
            THRESHOLD_PATH.read_text()
        )

        if (
            calibration["model_version"]
            != self.ai.model_version
        ):
            raise RuntimeError(
                "Model and calibration version mismatch."
            )

        self.threshold = float(
            calibration["threshold"]
        )

        self.pixel_reference = float(
            calibration["pixel_reference"]
        )

        HEATMAP_DIR.mkdir(
            parents=True, exist_ok=True
        )

    def inspect(self, image_path):

        image_path = Path(image_path)

        if not image_path.is_file():
            raise FileNotFoundError(image_path)

        inspection_id = uuid.uuid4().hex

        start = time.perf_counter()

        prediction = self.ai.predict(image_path)

        score = prediction["anomaly_score"]

        is_anomalous = score > self.threshold

        status = (
            "Needs review"
            if is_anomalous
            else "Looks normal"
        )

        heatmap_path = (
            HEATMAP_DIR / f"{inspection_id}.png"
        )

        generate_heatmap(
            image_path=image_path,
            anomaly_map=prediction["anomaly_map"],
            pixel_reference=self.pixel_reference,
            output_path=heatmap_path,
        )

        elapsed = time.perf_counter() - start

        return {
            "inspection_id": inspection_id,
            "ai_status": status,
            "is_anomalous": is_anomalous,
            "anomaly_score": round(score, 6),
            "threshold": self.threshold,
            "model_version": self.ai.model_version,
            "processing_time_ms": round(
                elapsed * 1000, 2
            ),
            "original_image": str(image_path),
            "heatmap_image": str(heatmap_path),
            "manual_decision": "Pending",
        }
