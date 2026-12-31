"""Turns text into a vector with the small model. Returns None when the model is not there."""

import logging
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)


class Model:
    def __init__(self, folder: str) -> None:
        import onnxruntime
        from tokenizers import Tokenizer

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        # The arena keeps the largest batch's memory for ever, which a 256 MB container cannot spare.
        options.enable_cpu_mem_arena = False
        self.session = onnxruntime.InferenceSession(
            str(Path(folder) / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.tokenizer = Tokenizer.from_file(str(Path(folder) / "tokenizer.json"))
        self.tokenizer.enable_truncation(256)
        self.tokenizer.no_padding()

    def vector(self, text: str) -> np.ndarray:
        """One text at a time, so a vector never depends on what else was in its batch."""
        ids = np.array([self.tokenizer.encode(text).ids], dtype=np.int64)
        hidden = self.session.run(
            None, {"input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids)}
        )[0][0]
        first = hidden[0]  # this model is read at its first token, not averaged
        return (first / np.linalg.norm(first)).astype(np.float32)


def load(folder: str | None) -> Model | None:
    if not folder:
        return None
    try:
        return Model(folder)
    except Exception:  # any load failure means the word method, which the page names
        log.warning("embedding model not loaded from %s", folder, exc_info=True)
        return None
