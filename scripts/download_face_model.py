from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from urllib.request import Request, urlopen

MODEL_NAME = "face_detection_yunet_2023mar.onnx"
MODEL_URL = (
    "https://huggingface.co/opencv/opencv_zoo/resolve/"
    "d4938dfc9d4ec5d098bfa33e98b3f3345a236586/"
    "models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
MODEL_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
MODEL_SIZE = 232589
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "models" / MODEL_NAME


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_model(destination: Path = DEFAULT_OUTPUT) -> Path:
    destination = Path(destination).expanduser().resolve()
    if destination.is_file():
        if destination.stat().st_size == MODEL_SIZE and sha256_file(destination) == MODEL_SHA256:
            print(f"YuNet model already verified: {destination}")
            return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{MODEL_NAME}.", suffix=".download", dir=str(destination.parent)
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        request = Request(MODEL_URL, headers={"User-Agent": "ZENTRYX-AI-model-setup/1.0"})
        with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
            total = 0
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MODEL_SIZE:
                    raise RuntimeError("Downloaded YuNet model is larger than the expected file.")
                output.write(chunk)
        if temporary.stat().st_size != MODEL_SIZE:
            raise RuntimeError(
                f"Incomplete YuNet model: expected {MODEL_SIZE} bytes, got {temporary.stat().st_size}."
            )
        actual_hash = sha256_file(temporary)
        if actual_hash != MODEL_SHA256:
            raise RuntimeError(f"YuNet model SHA-256 mismatch: {actual_hash}")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)

    print(f"YuNet model downloaded and SHA-256 verified: {destination}")
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download and verify the official OpenCV Zoo YuNet model.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Destination ONNX path.")
    args = parser.parse_args(argv)
    try:
        download_model(args.output)
    except Exception as exc:
        print(f"[MODEL ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
