"""Downloads the embedding model (all-MiniLM-L6-v2, Apache 2.0) at a pinned revision and checks each file."""

import hashlib
import sys
import urllib.request
from pathlib import Path

BASE = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"
FILES = {
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"),
    "tokenizer.json": ("tokenizer.json", "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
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
