"""Downloads the embedding model (BAAI bge-small-en-v1.5, MIT; Xenova ONNX export) at a pinned revision, checked."""

import hashlib
import sys
import urllib.request
from pathlib import Path

BASE = "https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3/"
FILES = {
    "model.onnx": ("onnx/model_quantized.onnx", "6c9c6101a956d62dfb5e7190c538226c0c5bb9cb27b651234b6df063ee7dbfe4"),
    "tokenizer.json": ("tokenizer.json", "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"),
}


def fetch(folder: str) -> str:
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    for name, (remote, digest) in FILES.items():
        path = target / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        with urllib.request.urlopen(BASE + remote, timeout=120) as response:
            body = response.read()
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError(f"{name}: the download does not match its checksum")
        path.write_bytes(body)
    return str(target)


if __name__ == "__main__":
    fetch(sys.argv[1])
