import warnings

from PIL import Image, ImageOps


def load_image(stream):
    """Decode an oriented, bounded PNG or JPEG as RGB."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(stream) as source:
                if source.format not in {"PNG", "JPEG"}:
                    raise ValueError("Only PNG and JPEG images are supported")
                if source.width * source.height > 20_000_000:
                    raise ValueError("Image resolution is too large")
                image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail((2048, 2048))
                return image
    except (OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError("Invalid or corrupted image") from error


def group_crops(image, layout):
    """Use controlled foreground detection or an explicit row/column grid."""
    if layout:
        rows, columns = layout
        return [
            image.crop((
                c * image.width // columns, r * image.height // rows,
                (c + 1) * image.width // columns, (r + 1) * image.height // rows,
            ))
            for r in range(rows) for c in range(columns)
        ]
    boxes = foreground_boxes(image)
    if not boxes:
        raise ValueError("No isolated products detected. Use a fixed-slot grid with one product per slot.")
    return [image.crop(box) for box in boxes]


def foreground_boxes(image):
    import cv2
    import numpy as np

    # Controlled capture assumes the corners show a uniform background.
    pixels = np.asarray(image).astype(np.int16)
    background = np.median(pixels[[0, 0, -1, -1], [0, -1, 0, -1]], axis=0)
    mask = (np.max(np.abs(pixels - background), axis=2) > 40).astype(np.uint8)
    kernel = np.ones((5, 5), dtype=np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    area = image.width * image.height
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if 0.005 * area <= cv2.contourArea(contour) <= 0.8 * area and w >= 12 and h >= 12:
            if x > 0 and y > 0 and x + w < image.width and y + h < image.height:
                boxes.append((x, y, x + w, y + h))
    if len(boxes) > 16:
        raise ValueError("Too many foreground regions. Use a fixed-slot grid.")
    return sorted(boxes, key=lambda box: (box[1] // 32, box[0]))


def video_observations(path):
    import math
    import cv2

    video = cv2.VideoCapture(str(path))
    previous = {}
    next_track = 1
    seen = 0
    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        frames = video.get(cv2.CAP_PROP_FRAME_COUNT)
        width = video.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = video.get(cv2.CAP_PROP_FRAME_HEIGHT)
        if not video.isOpened() or not all(math.isfinite(v) and v > 0 for v in (fps, frames, width, height)):
            raise ValueError("Could not open the video or read its metadata")
        if not 1 <= fps <= 120 or frames / fps > 30 or width * height > 1920 * 1080:
            raise ValueError("Use a video up to 30 seconds and 1920×1080")
        for index in range(0, int(frames), max(1, round(fps))):
            video.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = video.read()
            if not ok:
                continue
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            available = dict(previous)
            previous = {}
            timestamp = round(index / fps * 1000)
            for box in foreground_boxes(image):
                x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                nearest = min(available, key=lambda key: math.dist((x, y), available[key]), default=None)
                if nearest is not None and math.dist((x, y), available[nearest]) < image.width * 0.15:
                    track = nearest
                    del available[track]
                else:
                    track = next_track
                    next_track += 1
                previous[track] = (x, y)
                yield image.crop(box), timestamp, track
                seen += 1
                if seen >= 60:
                    return
    finally:
        video.release()
    if not seen:
        raise ValueError("No products detected. Use a static camera and plain, contrasting background.")
