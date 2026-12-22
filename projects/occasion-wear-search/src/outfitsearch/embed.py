"""Sentence embeddings with a quantized MiniLM on CPU."""

import os
import urllib.request
from pathlib import Path

import numpy as np

REPO = "Xenova/all-MiniLM-L6-v2"
REVISION = "751bff37182d3f1213fa05d7196b954e230abad9"
FILES = {"model.onnx": "onnx/model_quantized.onnx", "tokenizer.json": "tokenizer.json"}


def model_dir() -> Path:
    return Path(os.environ.get("MODEL_DIR") or Path.home() / ".cache" / "occasion-wear-search")


def ensure_model() -> Path:
    folder = model_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, remote in FILES.items():
        target = folder / name
        if not target.exists():
            part = target.with_suffix(".part")
            urllib.request.urlretrieve(f"https://huggingface.co/{REPO}/resolve/{REVISION}/{remote}", part)
            part.replace(target)
    return folder


class Embedder:
    def __init__(self) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder = ensure_model()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.enable_truncation(128)

    def __call__(self, texts: list[str]) -> np.ndarray:
        rows = []
        for text in texts:
            encoded = self.tokenizer.encode(text)
            ids = np.array([encoded.ids], dtype=np.int64)
            mask = np.ones_like(ids)
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            names = {i.name for i in self.session.get_inputs()}
            out = self.session.run(None, {k: v for k, v in feed.items() if k in names})[0]
            vector = out[0].mean(axis=0)
            rows.append(vector / np.linalg.norm(vector))
        return np.array(rows, dtype=np.float32)


if __name__ == "__main__":
    ensure_model()
