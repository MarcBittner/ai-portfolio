"""Build step, run once: vectors for every free-text line, from all-MiniLM-L6-v2 (ONNX, Apache-2.0).

Usage: python tools/embed.py <folder with model.onnx and tokenizer.json>
The model is the one chromadb fetches: chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz
Needs: pip install numpy onnxruntime "tokenizers<1"
"""
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from scrapcause import plant, search  # noqa: E402

folder = Path(sys.argv[1])
tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
session = onnxruntime.InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"])
texts = {search.QUESTION}
texts |= {p["text"] for p in plant.procedures() if p["kind"] == "prose"}
texts |= {n["text"] for case in plant.cases() for n in plant.records(case)["notes"]}
vectors = {}
for text in sorted(texts):
    enc = tokenizer.encode(text)
    feed = {"input_ids": np.array([enc.ids]), "attention_mask": np.array([enc.attention_mask]),
            "token_type_ids": np.array([enc.type_ids])}
    mask = np.array(enc.attention_mask)[:, None]  # padding tokens stay out of the mean
    pooled = (session.run(None, feed)[0][0] * mask).sum(axis=0) / mask.sum()
    vectors[search.key(text)] = [round(float(x), 4) for x in pooled / np.linalg.norm(pooled)]
(plant.DATA / "vectors.json").write_text(json.dumps(vectors, separators=(",", ":")))
print(len(vectors), "vectors")
