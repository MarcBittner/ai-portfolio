"""Writes the made-up sample model files. It only ever serialises; nothing here reads a pickle back."""

import hashlib
import json
import pickle
from pathlib import Path

import numpy as np
from safetensors.numpy import save

OUT = Path(__file__).resolve().parents[1] / "src" / "modelcheck" / "samples"
MESSAGE = "This line was printed by code hidden inside a model file."


class RunsOnOpen:
    def __reduce__(self):
        return (exec, (f"print({MESSAGE!r})",))


def weights(seed, rows, cols):
    rng = np.random.default_rng(seed)
    return {
        "layer.weight": rng.standard_normal((rows, cols), dtype=np.float32),
        "layer.bias": rng.standard_normal(cols, dtype=np.float32),
    }


def build():
    published = save(weights(3, 64, 16))
    changed = bytearray(published)
    changed[-64:] = bytes(64)
    files = [
        ("ticket-router.safetensors", save(weights(1, 64, 8)), "apache-2.0", "Sends support tickets to a team."),
        (
            "spam-filter.pkl",
            pickle.dumps({**weights(2, 32, 2), "setup": RunsOnOpen()}, protocol=4),
            "mit",
            "Marks unwanted mail.",
        ),
        ("reply-ranker.safetensors", bytes(changed), "mit", "Orders suggested replies."),
        ("image-sorter.safetensors", save(weights(4, 48, 12)), "cc-by-nc-4.0", "Sorts photos by subject."),
        ("doc-tagger.pkl", pickle.dumps(weights(5, 40, 6), protocol=4), "apache-2.0", "Adds topic tags to documents."),
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    catalog = []
    for name, data, licence, about in files:
        (OUT / name).write_bytes(data)
        # reply-ranker keeps the fingerprint of what the publisher released, not of the bytes that arrived.
        expected = published if name.startswith("reply-ranker") else data
        catalog.append(
            {"name": name, "licence": licence, "about": about, "sha256": hashlib.sha256(expected).hexdigest()}
        )
    (OUT / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")


if __name__ == "__main__":
    build()
