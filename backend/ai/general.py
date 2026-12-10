"""Offline-only general inspection model adapters."""
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re
from time import perf_counter

from PIL import Image

WINCLIP_URL = "https://github.com/mlfoundations/open_clip/releases/download/v0.2-weights/vit_b_16_plus_240-laion400m_e31-8fb26589.pt"
SSDLITE_URL = "https://download.pytorch.org/models/ssdlite320_mobilenet_v3_large_coco-a79551df.pth"
WINCLIP_SHA256 = "8fb26589b9a8bab2e7a683d280e48df89b8e742f3a82132707282620b36facba"
SSDLITE_SHA256 = "a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2"
WINCLIP_VERSION = "anomalib-winclip/2.8.0+openclip/3.3.0:ViT-B-16-plus-240/laion400m_e31"
SSDLITE_VERSION = "torchvision-ssdlite320-mobilenet-v3/COCO_V1"
SSD_THRESHOLD = 0.50
DINO_THRESHOLD = 0.35
MAX_REGIONS = 8


class ModelUnavailable(RuntimeError):
    pass


def checkpoint_digest(path, expected):
    if not path.is_file():
        raise ModelUnavailable(f"Required local weights are missing: {path.name}")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != expected:
        raise ModelUnavailable(f"Weight checksum does not match the official release: {path.name}")
    return digest


class WinClip:
    def __init__(self, directory, prompt="", references=()):
        self.checkpoint = checkpoint_digest(directory / "winclip.pt", WINCLIP_SHA256)
        try:
            import torch
            from torchvision.transforms import Compose, Normalize, Resize, ToTensor, InterpolationMode
            from anomalib.models.image.winclip import torch_model
        except ImportError as error:
            raise ModelUnavailable("Install the local WinCLIP dependencies first.") from error

        torch.set_num_threads(min(torch.get_num_threads(), 4))
        self.transform = Compose([
            Resize((240, 240), interpolation=InterpolationMode.BICUBIC),
            ToTensor(),
            Normalize((0.48145466, 0.4578275, 0.40821073), (0.26862954, 0.26130258, 0.27577711)),
        ])
        refs = torch.stack([self.transform(image) for image in references]) if references else None
        # Anomalib 2.8 pins its pretrained tag at module level. OpenCLIP accepts
        # an explicit checkpoint path in that slot. Construction runs under the
        # application's single compute reservation.
        original = torch_model.PRETRAINED
        try:
            torch_model.PRETRAINED = str((directory / "winclip.pt").resolve())
            with torch.no_grad():
                self.model = torch_model.WinClipModel(
                    class_name=prompt or "product", reference_images=refs,
                ).eval()
        except ImportError as error:
            raise ModelUnavailable("Install the local OpenCLIP dependencies first.") from error
        finally:
            torch_model.PRETRAINED = original

    def set_prompt(self, prompt):
        import torch

        with torch.no_grad():
            self.model.setup(class_name=prompt or "product")

    def predict(self, image):
        import numpy as np

        started = perf_counter()
        result = self.model(self.transform(image).unsqueeze(0))
        score = float(result.pred_score.detach().cpu().item())
        values = result.anomaly_map.detach().cpu().numpy()[0].astype(np.float32)
        if not math.isfinite(score) or values.ndim != 2 or not np.isfinite(values).all():
            raise ValueError("WinCLIP returned a non-finite score or map")
        return score, values, (perf_counter() - started) * 1000


@dataclass(frozen=True)
class Region:
    box: tuple[int, int, int, int]
    label: str
    confidence: float
    version: str


def bounded_region(coords, size, label, confidence, version):
    if len(coords) != 4 or not all(math.isfinite(value) for value in (*coords, confidence)):
        return None
    width, height = size
    x1, y1, x2, y2 = [round(max(0, min(value, limit))) for value, limit in zip(coords, (width, height, width, height))]
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    return Region((x1, y1, x2, y2), label[:160], float(confidence), version)


def label_matches(label, prompt):
    if not prompt:
        return True
    words = re.findall(r"[a-z0-9]+", label.casefold())
    phrase = " ".join(re.findall(r"[a-z0-9]+", prompt.casefold()))
    return bool(words) and bool(re.search(r"\b" + re.escape(" ".join(words)) + r"s?\b", phrase))


class SSDLite:
    def __init__(self, directory):
        path = directory / "ssdlite.pth"
        digest = checkpoint_digest(path, SSDLITE_SHA256)
        try:
            import torch
            from torchvision.models.detection import (
                SSDLite320_MobileNet_V3_Large_Weights, ssdlite320_mobilenet_v3_large,
            )
        except ImportError as error:
            raise ModelUnavailable("Install the local TorchVision detection dependencies.") from error
        torch.set_num_threads(min(torch.get_num_threads(), 4))
        weights = SSDLite320_MobileNet_V3_Large_Weights.COCO_V1
        self.transform = weights.transforms()
        self.categories = weights.meta["categories"]
        self.version = f"{SSDLITE_VERSION}:{digest}"
        self.model = ssdlite320_mobilenet_v3_large(
            weights=None, weights_backbone=None, num_classes=len(self.categories),
        ).eval()
        self.model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))

    def detect(self, image, prompt):
        import torch

        with torch.inference_mode():
            prediction = self.model([self.transform(image)])[0]
        regions = []
        for bounds, class_id, score in zip(prediction["boxes"], prediction["labels"], prediction["scores"]):
            label = self.categories[int(class_id)]
            if float(score) < SSD_THRESHOLD or label == "N/A" or not label_matches(label, prompt):
                continue
            region = bounded_region(bounds.tolist(), image.size, label, float(score), self.version)
            if region:
                regions.append(region)
            if len(regions) == MAX_REGIONS:
                break
        return regions


class GroundingDino:
    def __init__(self, directory):
        import json
        import torch

        torch.set_num_threads(min(torch.get_num_threads(), 4))

        folder = directory / "grounding-dino-tiny"
        try:
            from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        except ImportError as error:
            raise ModelUnavailable("Grounding DINO requires optional transformers.") from error
        try:
            metadata = json.loads((folder / "qv-checkpoint.json").read_text())
            revision = metadata["revision"]
            if not re.fullmatch(r"[0-9a-f]{40}", revision):
                raise ValueError("Invalid checkpoint revision")
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise ModelUnavailable("Grounding DINO Tiny is not installed in the local cache.") from error
        source = metadata.get("source", "IDEA-Research/grounding-dino-tiny")
        self.version = f"{source[:150]}:{revision}"
        self.processor = AutoProcessor.from_pretrained(folder, local_files_only=True, trust_remote_code=False)
        model, diagnostics = AutoModelForZeroShotObjectDetection.from_pretrained(
            folder, local_files_only=True, trust_remote_code=False, use_safetensors=True,
            output_loading_info=True,
        )
        if any(diagnostics[key] for key in ("missing_keys", "mismatched_keys", "error_msgs")):
            raise ModelUnavailable("Grounding DINO weights did not fully initialize the model.")
        self.model = model.eval()

    def detect(self, image, prompt):
        import torch

        if not prompt.strip():
            raise ModelUnavailable("Grounding DINO needs a specific object description.")
        inputs = self.processor(
            images=image, text=prompt.lower().rstrip(".") + ".", return_tensors="pt",
            size={"shortest_edge": 640, "longest_edge": 960},
        )
        with torch.inference_mode():
            outputs = self.model(**inputs)
        result = self.processor.post_process_grounded_object_detection(
            outputs, inputs.input_ids, threshold=DINO_THRESHOLD,
            text_threshold=0.25, target_sizes=[(image.height, image.width)],
        )[0]
        regions = []
        for index in result["scores"].argsort(descending=True).tolist():
            region = bounded_region(
                result["boxes"][index].tolist(), image.size, result["text_labels"][index],
                float(result["scores"][index]), self.version,
            )
            if region:
                regions.append(region)
            if len(regions) == MAX_REGIONS:
                break
        return regions


def load_detector(name, directory):
    return GroundingDino(directory) if name == "grounding_dino" else SSDLite(directory)


def blend_evidence(canvas, box, values):
    import numpy as np

    x1, y1, x2, y2 = box
    # WinCLIP values are raw similarity-derived responses in [0, 1]. Use a
    # fixed, documented scale rather than per-image stretching.
    strength = Image.fromarray(np.uint8(np.clip(values, 0, 1) * 255)).resize(
        (x2 - x1, y2 - y1), Image.Resampling.BILINEAR,
    )
    alpha = strength.point(lambda value: value * 0.45)
    canvas.paste(Image.new("RGB", strength.size, (255, 68, 12)), (x1, y1), alpha)
    return strength
