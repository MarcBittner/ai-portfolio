import numpy as np
import torch

from .synth import LABELS, H, W, render

MAXW, CHARS, CH, CW = 72, 14, 12, 40
N_CLASSES = len(LABELS)


def char_ids(text):
    ids = [1 + (ord(c) % 127) for c in text[:CHARS]]
    return ids + [0] * (CHARS - len(ids))


def encode(docs, shading=True, noise=0.0):
    n = len(docs)
    chars = np.zeros((n, MAXW, CHARS), np.int64)
    box = np.zeros((n, MAXW, 4), np.float32)
    crop = np.zeros((n, MAXW, CH, CW), np.float32)
    mask = np.zeros((n, MAXW), bool)
    label = np.zeros((n, MAXW), np.int64)
    for i, doc in enumerate(docs):
        page = 1.0 - np.asarray(render(doc, shading, noise), np.float32) / 255.0
        for j, w in enumerate(doc.words[:MAXW]):
            chars[i, j] = char_ids(w.text)
            box[i, j] = (w.x / W, w.y / H, w.w / W, w.h / H)
            x0, y0 = max(w.x - 8, 0), max(w.y - 4, 0)
            patch = page[y0:y0 + CH * 2, x0:x0 + CW * 2][::2, ::2]
            crop[i, j, :patch.shape[0], :patch.shape[1]] = patch
            mask[i, j] = True
            label[i, j] = w.label
    return {k: torch.from_numpy(v) for k, v in (("chars", chars), ("box", box), ("crop", crop), ("mask", mask), ("label", label))}
