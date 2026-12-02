
from pathlib import Path

import cv2
import numpy as np

from PIL import Image


def generate_heatmap(
    image_path,
    anomaly_map,
    pixel_reference,
    output_path,
):
    image_path = Path(image_path)
    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True, exist_ok=True
    )

    with Image.open(image_path) as image:
        original = np.array(image.convert("RGB"))

    height, width = original.shape[:2]

    resized_map = cv2.resize(
        anomaly_map.astype(np.float32),
        (width, height),
        interpolation=cv2.INTER_LINEAR,
    )

    reference = max(float(pixel_reference), 1e-8)

    normalized = np.clip(
        resized_map / (2.0 * reference),
        0,
        1,
    )

    heatmap = cv2.applyColorMap(
        (normalized * 255).astype(np.uint8),
        cv2.COLORMAP_JET,
    )

    heatmap = cv2.cvtColor(
        heatmap, cv2.COLOR_BGR2RGB
    )

    strength = np.clip(
        (normalized - 0.5) * 2,
        0,
        1,
    )

    alpha = (strength * 0.65)[..., None]

    overlay = (
        original.astype(np.float32) * (1 - alpha)
        + heatmap.astype(np.float32) * alpha
    )

    overlay = np.clip(
        overlay, 0, 255
    ).astype(np.uint8)

    Image.fromarray(overlay).save(output_path)

    return output_path
