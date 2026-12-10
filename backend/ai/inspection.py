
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

    def __init__(
        self,
        heatmap_dir=HEATMAP_DIR,
        model_path=None,
        calibration_path=THRESHOLD_PATH,
    ):

        self.ai = (
            QualityVisionAI(model_path=model_path)
            if model_path is not None
            else QualityVisionAI()
        )

        calibration = json.loads(
            Path(calibration_path).read_text()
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

        self.heatmap_dir = Path(heatmap_dir)

        self.heatmap_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    def inspect(self, image_path):

        image_path = Path(image_path)

        if not image_path.is_file():
            raise FileNotFoundError(image_path)

        inspection_id = uuid.uuid4().hex

        start = time.perf_counter()

        prediction = self.ai.predict(image_path)

        score = float(
            prediction["anomaly_score"]
        )

        anomaly_map = prediction["anomaly_map"]

        is_anomalous = score > self.threshold

        ai_status = (
            "Needs review"
            if is_anomalous
            else "Looks normal"
        )

        heatmap_path = (
            self.heatmap_dir / f"{inspection_id}.png"
        )

        try:

            generate_heatmap(
                image_path=image_path,
                anomaly_map=anomaly_map,
                pixel_reference=self.pixel_reference,
                output_path=heatmap_path,
            )

        except Exception:

            heatmap_path.unlink(missing_ok=True)
            raise

        processing_time_ms = (
            time.perf_counter() - start
        ) * 1000

        return {
            "inspection_id": inspection_id,
            "ai_status": ai_status,
            "is_anomalous": is_anomalous,
            "anomaly_score": score,
            "threshold": self.threshold,
            "model_version": self.ai.model_version,
            "processing_time_ms": round(
                processing_time_ms, 2
            ),
            "original_image": str(image_path),
            "heatmap_image": str(heatmap_path),
            "manual_decision": "Pending",
        }
