
from pathlib import Path

import torch
import numpy as np

from PIL import Image
from torchvision import transforms
from anomalib.models import Patchcore

ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    ROOT / "artifacts" / "models"
    / "patchcore_bottle_v1.pt"
)


class QualityVisionAI:

    def __init__(self, model_path=MODEL_PATH):

        torch.set_num_threads(4)

        self.model_path = Path(model_path)

        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Trained model not found: {self.model_path}"
            )

        checkpoint = torch.load(
            self.model_path,
            map_location="cpu",
            weights_only=True,
        )

        self.image_size = checkpoint["image_size"]
        self.model_version = checkpoint["model_version"]

        wrapper = Patchcore(
            backbone=checkpoint["backbone"],
            layers=checkpoint["layers"],
            pre_trained=False,
            coreset_sampling_ratio=checkpoint["coreset_ratio"],
            num_neighbors=checkpoint["num_neighbors"],
        )

        self.model = wrapper.model.to("cpu")

        state = checkpoint["model_state_dict"]

        if "memory_bank" not in state:
            raise RuntimeError("Saved memory bank is missing.")

        self.model.memory_bank = torch.empty_like(
            state["memory_bank"]
        )

        self.model.load_state_dict(state, strict=True)
        self.model.eval()

        if self.model.memory_bank.numel() == 0:
            raise RuntimeError("Saved memory bank is empty.")

        self.transform = transforms.Compose([
            transforms.Resize(
                (self.image_size, self.image_size)
            ),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225],
            ),
        ])

        print("QualityVision AI loaded successfully.")
        print("Model version:", self.model_version)
        print(
            "Memory bank:",
            tuple(self.model.memory_bank.shape)
        )

    def predict(self, image_path):

        with Image.open(image_path) as image:
            image = image.convert("RGB")
            tensor = self.transform(image).unsqueeze(0)

        with torch.inference_mode():
            result = self.model(tensor)

        score = float(
            result.pred_score.detach().cpu().item()
        )

        anomaly_map = (
            result.anomaly_map
            .detach()
            .cpu()
            .squeeze()
            .numpy()
        )

        if not np.isfinite(score):
            raise RuntimeError("Invalid anomaly score.")

        if not np.isfinite(anomaly_map).all():
            raise RuntimeError("Invalid anomaly map.")

        return {
            "anomaly_score": score,
            "anomaly_map": anomaly_map,
            "model_version": self.model_version,
        }
