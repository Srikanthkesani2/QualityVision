"""Measure a local model against an independently labeled photo/video manifest."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
import os
from pathlib import Path
import resource
import socket
import sys
from time import perf_counter

import numpy as np
from PIL import Image, ImageDraw

from backend.ai.general import WinClip, WINCLIP_VERSION, blend_evidence, load_detector
from backend.media import load_image


def local_path(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Manifest path is outside its directory: {value}")
    return path


def read_sample(root, sample):
    if "image" in sample:
        with local_path(root, sample["image"]).open("rb") as stream:
            return load_image(stream)
    import cv2

    timestamp = sample["timestamp_ms"]
    if type(timestamp) not in (float, int) or not np.isfinite(timestamp) or not 0 <= timestamp < 20_000:
        raise ValueError("Use a timestamp within the first 20 seconds")
    video = cv2.VideoCapture(str(local_path(root, sample["video"])))
    try:
        if not video.isOpened():
            raise ValueError("Could not open benchmark video")
        source_fps = video.get(cv2.CAP_PROP_FPS)
        width, height = video.get(cv2.CAP_PROP_FRAME_WIDTH), video.get(cv2.CAP_PROP_FRAME_HEIGHT)
        if not 0 < width <= 1920 or not 0 < height <= 1080 or not 1 <= source_fps <= 120:
            raise ValueError("Invalid benchmark video dimensions or frame rate")
        frame_index = round(timestamp * source_fps / 1000)
        if frame_index >= video.get(cv2.CAP_PROP_FRAME_COUNT):
            raise ValueError("Video timestamp exceeds available frames")
        video.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ok, frame = video.read()
        if not ok:
            raise ValueError("Could not decode benchmark frame")
        return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        video.release()


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    overlap = max(0, x2 - x1) * max(0, y2 - y1)
    total = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - overlap
    return overlap / total if total else 0


def normalized(box):
    if len(box) != 4 or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        raise ValueError("Expected xyxy coordinates normalized to [0, 1]")
    return box


def detector_metrics(regions, truth):
    predictions = sorted(regions, key=lambda result: result["confidence"], reverse=True)
    unmatched = set(range(len(truth)))
    matches = 0
    for estimate in predictions:
        same_label = [index for index in unmatched if truth[index]["label"].casefold() == estimate["label"].casefold()]
        best = max(same_label, key=lambda index: iou(estimate["box"], truth[index]["box"]), default=None)
        if best is not None and iou(estimate["box"], truth[best]["box"]) >= 0.5:
            matches += 1
            unmatched.remove(best)
    return {"tp": matches, "fp": len(predictions) - matches, "fn": len(unmatched)}


def localization(values, boxes, threshold):
    truth = np.zeros(values.shape, dtype=bool)
    for x1, y1, x2, y2 in boxes:
        height, width = values.shape
        truth[int(y1 * height):int(np.ceil(y2 * height)), int(x1 * width):int(np.ceil(x2 * width))] = True
    predicted = values >= threshold
    union = np.count_nonzero(truth | predicted)
    return float(np.count_nonzero(truth & predicted) / union) if union else None


def make_smoke(root):
    image = Image.new("RGB", (300, 260), "white")
    ImageDraw.Draw(image).ellipse((30, 40, 230, 200), fill="blue")
    image.save(root / "synthetic.png")
    return [{"image": "synthetic.png", "kind": "synthetic", "prompt": "bottle"}]


def set_offline():
    os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})

    def disabled(*args, **kwargs):
        raise RuntimeError("Benchmark forbids outbound model downloads")

    socket.create_connection = disabled
    socket.socket.connect = disabled
    socket.socket.connect_ex = disabled


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--smoke", action="store_true", help="Use a synthetic image for a pipeline check only")
    parser.add_argument("--engine", choices=["winclip", "ssdlite", "grounding_dino"], required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--score-threshold", type=float, help="Preregistered evaluation threshold from a separate validation set")
    parser.add_argument("--map-threshold", type=float, help="Preregistered response-map threshold for rectangular-label IoU")
    parser.add_argument("--smoke-reference", action="store_true", help="Include one synthetic normal reference during smoke testing")
    args = parser.parse_args()
    if bool(args.manifest) == args.smoke or (args.smoke_reference and not args.smoke):
        parser.error("Select exactly one of --manifest and --smoke")
    for threshold in (args.score_threshold, args.map_threshold):
        if threshold is not None and not 0 <= threshold <= 1:
            parser.error("Evaluation thresholds must be between 0 and 1")
    args.output.mkdir(parents=True, exist_ok=False)
    root = args.output.resolve() if args.smoke else args.manifest.resolve().parent
    samples = make_smoke(root) if args.smoke else json.loads(args.manifest.read_text())["samples"]
    if not samples:
        parser.error("The manifest needs at least one sample")
    set_offline()
    load_seconds = 0.0
    results = []
    counts = Counter()
    detector = None
    if args.engine != "winclip":
        started = perf_counter()
        detector = load_detector(args.engine, args.model_dir)
        load_seconds = perf_counter() - started
    for index, sample in enumerate(samples):
        kind = sample["kind"]
        if kind not in {"smartphone_photo", "smartphone_video", "public_demo_photo", "synthetic"}:
            raise ValueError("Each sample requires an explicit provenance kind")
        if kind != "synthetic" and not all(sample.get(field) for field in ("source", "material", "lighting", "background")):
            raise ValueError("Real samples require source, material, lighting and background metadata")
        image = read_sample(root, sample)
        record = {"sample_index": index, "labels": sample, "engine": args.engine}
        prompt = sample.get("prompt", "")
        if detector is None:
            references = []
            for name in sample.get("normal_references", []):
                if name == sample.get("image"):
                    raise ValueError("Normal reference and evaluation image must be distinct")
                with local_path(root, name).open("rb") as reference:
                    references.append(load_image(reference))
            if args.smoke_reference:
                references = [image]
            if len(references) > 4:
                raise ValueError("WinCLIP supports at most four references in this benchmark")
            started = perf_counter()
            model = WinClip(args.model_dir, prompt, references)
            load_seconds += perf_counter() - started
            score, values, elapsed_ms = model.predict(image)
            annotated = image.copy()
            response = blend_evidence(annotated, (0, 0, image.width, image.height), values)
            response.save(args.output / f"map-{index}.png")
            np.save(args.output / f"map-{index}.npy", values, allow_pickle=False)
            annotated.save(args.output / f"overlay-{index}.png")
            record.update(
                score=score, inference_ms=elapsed_ms, checkpoint=model.checkpoint,
                version=WINCLIP_VERSION, reference_count=len(references),
            )
            del model
            if kind != "synthetic":
                if sample.get("anomaly") not in {"normal", "damaged"}:
                    raise ValueError("WinCLIP real samples require a normal/damaged label")
                positive = sample["anomaly"] == "damaged"
                counts["damaged" if positive else "normal"] += 1
                if args.score_threshold is not None:
                    alert = score >= args.score_threshold
                    counts["tp" if alert and positive else "fp" if alert else "fn" if positive else "tn"] += 1
                if positive and args.map_threshold is not None and sample.get("damage_boxes"):
                    record["damage_box_mask_iou"] = localization(
                        values, [normalized(box) for box in sample["damage_boxes"]], args.map_threshold,
                    )
        else:
            started = perf_counter()
            regions = detector.detect(image, prompt)
            record["inference_ms"] = (perf_counter() - started) * 1000
            record["detector_version"] = detector.version
            record["regions"] = [
                {**asdict(region), "box": [value / limit for value, limit in
                  zip(region.box, (image.width, image.height, image.width, image.height))]}
                for region in regions
            ]
            preview = image.copy()
            draw = ImageDraw.Draw(preview)
            for region in regions:
                draw.rectangle(region.box, outline="cyan", width=2)
            preview.save(args.output / f"regions-{index}.png")
            if kind != "synthetic":
                truth = [{"box": normalized(item["box"]), "label": item["label"]} for item in sample["objects"]]
                counts.update(detector_metrics(record["regions"], truth))
        results.append(record)

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    precision_den = counts["tp"] + counts["fp"]
    recall_den = counts["tp"] + counts["fn"]
    ious = [row["damage_box_mask_iou"] for row in results if row.get("damage_box_mask_iou") is not None]
    report = {
        "engine": args.engine, "device": "CPU", "platform": sys.platform,
        "peak_rss_mib": rss / (1024 * 1024 if sys.platform == "darwin" else 1024),
        "model_load_seconds_total": load_seconds,
        "counts_by_provenance": dict(Counter(sample["kind"] for sample in samples)),
        "mean_inference_ms": float(np.mean([row["inference_ms"] for row in results])),
        "score_threshold": args.score_threshold, "map_threshold": args.map_threshold,
        "labeled_counts": dict(counts), "precision": counts["tp"] / precision_den if precision_den else None,
        "recall": counts["tp"] / recall_den if recall_den else None,
        "mean_damage_box_mask_iou": float(np.mean(ious)) if ious else None,
        "localization_sample_count": len(ious),
        "real_world_gate": "requires independent assessment; this report does not declare a pass",
        "samples": results,
    }
    (args.output / "benchmark.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps({key: value for key, value in report.items() if key != "samples"}, indent=2))


if __name__ == "__main__":
    main()
