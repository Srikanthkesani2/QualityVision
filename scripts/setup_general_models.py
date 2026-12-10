"""Fetch the pinned experimental model weights once, with checksum verification."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from uuid import uuid4

from backend.ai.general import (
    SSDLITE_SHA256, SSDLITE_URL, WINCLIP_SHA256, WINCLIP_URL, checkpoint_digest, ModelUnavailable,
)


def install_weight(directory, filename, source, expected):
    destination = directory / filename
    try:
        checkpoint_digest(destination, expected)
        print(f"Verified cached {filename}")
        return
    except ModelUnavailable:
        pass
    partial = directory / f".download-{uuid4().hex}"
    try:
        digest = hashlib.sha256()
        print(f"Downloading {filename}", flush=True)
        with urlopen(source, timeout=90) as response, partial.open("xb") as file:
            while chunk := response.read(2 * 1024 * 1024):
                file.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise RuntimeError(f"Official checkpoint checksum mismatch: {filename}")
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def install_dino(directory):
    from huggingface_hub import snapshot_download

    target = directory / "grounding-dino-tiny"
    if (target / "qv-checkpoint.json").is_file():
        print("Grounding DINO Tiny already installed")
        return
    if target.exists():
        raise RuntimeError("Existing incomplete Grounding DINO Tiny directory. Move it aside before setup.")
    source = "IDEA-Research/grounding-dino-tiny"
    assets = ("*.json", "vocab.txt", "model.safetensors")
    with TemporaryDirectory(prefix=".dino-", dir=directory) as temp:
        snapshot = Path(snapshot_download(source, allow_patterns=list(assets)))
        copied = Path(temp) / "model"
        shutil.copytree(snapshot, copied, ignore=shutil.ignore_patterns(".cache", "*.bin"))
        if not (copied / "model.safetensors").is_file():
            raise RuntimeError("Required safetensors weights are absent")
        (copied / "qv-checkpoint.json").write_text(json.dumps({
            "source": source, "revision": snapshot.name,
        }))
        copied.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path("artifacts/models/general"))
    parser.add_argument("--grounding-dino", action="store_true")
    args = parser.parse_args()
    args.model_dir.mkdir(parents=True, exist_ok=True)
    install_weight(args.model_dir, "winclip.pt", WINCLIP_URL, WINCLIP_SHA256)
    install_weight(args.model_dir, "ssdlite.pth", SSDLITE_URL, SSDLITE_SHA256)
    if args.grounding_dino:
        install_dino(args.model_dir)


if __name__ == "__main__":
    main()
