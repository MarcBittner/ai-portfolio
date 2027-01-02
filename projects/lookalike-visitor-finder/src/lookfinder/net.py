"""The trained model run in NumPy: the same arithmetic as looktrain/model.py, checked against its outputs."""

import numpy as np

from . import count, world

WIDTH, HEADS, LAYERS = 64, 4, 2
MAX_WORDS = max(len(w) for w in count.TITLE_WORDS)
# Row N_PAGES is the padding page. Word 0 is the padding word.
PAGE_WORDS = np.zeros((count.N_PAGES + 1, MAX_WORDS), np.int32)
for _p, _ws in enumerate(count.TITLE_WORDS):
    PAGE_WORDS[_p, : len(_ws)] = [w + 1 for w in _ws]
PAD = count.N_PAGES


def tokens(histories, until=world.DAYS + 1, length=None):
    """Page ids and day gaps, padded. `until` is the day the gaps are counted back from."""
    untils = np.broadcast_to(until, len(histories))
    length = length or max(1, max(len(h) for h in histories))
    pages = np.full((len(histories), length), PAD, np.int32)
    ages = np.zeros((len(histories), length), np.int32)
    for i, history in enumerate(histories):
        for j, (day, page) in enumerate(history[-length:]):
            pages[i, j] = page
            ages[i, j] = min(int(untils[i]) - day, world.DAYS)
    return pages, ages


def _norm(x, scale, shift):
    x = x - x.mean(-1, keepdims=True)
    return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-5) * scale + shift


def _forward(w, pages, ages):
    batch, length = pages.shape
    mask = pages != PAD
    words = PAGE_WORDS[pages]
    known = (words > 0)[..., None]
    x = (w["words"][words] * known).sum(2) / np.maximum(known.sum(2), 1) + w["ages"][ages]
    blocked = np.where(mask, 0.0, -1e9).astype(x.dtype)[:, None, None, :]
    for i in range(LAYERS):
        h = _norm(x, w[f"{i}.n1s"], w[f"{i}.n1b"])
        q, k, v = (
            (h @ w[f"{i}.{name}"]).reshape(batch, length, HEADS, WIDTH // HEADS).transpose(0, 2, 1, 3)
            for name in "qkv"
        )
        a = q @ k.transpose(0, 1, 3, 2) / np.sqrt(WIDTH // HEADS).astype(x.dtype) + blocked
        a = np.exp(a - a.max(-1, keepdims=True))
        a /= a.sum(-1, keepdims=True)
        x = x + (a @ v).transpose(0, 2, 1, 3).reshape(batch, length, WIDTH) @ w[f"{i}.o"]
        h = _norm(x, w[f"{i}.n2s"], w[f"{i}.n2b"])
        x = x + np.maximum(h @ w[f"{i}.f1"] + w[f"{i}.b1"], 0) @ w[f"{i}.f2"] + w[f"{i}.b2"]
    x = _norm(x, w["ns"], w["nb"])
    pooled = (x * mask[..., None]).sum(1) / np.maximum(mask.sum(1), 1)[:, None]
    out = pooled @ w["out"]
    return out / np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-12)


def encode(weights, histories):
    """One vector of length 64 for each history. Similar lengths go together, long ones few at a time."""
    order = np.argsort([len(h) for h in histories], kind="stable")
    out = np.zeros((len(histories), WIDTH), np.float32)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and end - start < 64 and (end - start + 1) * len(histories[order[end]]) ** 2 < 400_000:
            end += 1
        pick = order[start:end]
        out[pick] = _forward(weights, *tokens([histories[i] for i in pick]))
        start = end
    return out


def load(path):
    with np.load(path, allow_pickle=False) as f:
        return {k: f[k] for k in f.files}
