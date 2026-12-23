"""The small model, the two things it is compared with, and the training loop."""
import hashlib
import re
import zlib
from itertools import pairwise

import numpy as np

from .data import LABELS

DIM = 4096
PHONE = re.compile(r"\b\d{3}-\d{4}\b")


def clean(text):
    return " ".join(PHONE.sub("<phone>", text.lower()).split())


def features(text):
    words = re.findall(r"[a-z#<>]+", clean(text))
    # A negator is glued to the next word so "not crushed" and "crushed" differ.
    marked = [f"neg_{w}" if i and words[i - 1] in ("not", "no", "nothing") else w for i, w in enumerate(words)]
    grams = marked + [f"{a}_{b}" for a, b in pairwise(marked)]
    for w in marked:
        padded = f"^{w}$"
        grams += [padded[i:i + 3] for i in range(len(padded) - 2)]
    vec = np.zeros(DIM, dtype=np.float32)
    for g in grams:
        vec[zlib.crc32(g.encode()) % DIM] += 1.0
    norm = np.linalg.norm(vec)
    return vec / norm if norm else vec


def matrix(texts):
    return np.stack([features(t) for t in texts])


def softmax(z):
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def train(x, targets, weights=None, epochs=120, lr=6.0, decay=1e-4):
    """Softmax regression against soft or hard targets; `weights` set means fine-tuning."""
    w = np.zeros((DIM, len(LABELS)), dtype=np.float32) if weights is None else weights.copy()
    for _ in range(epochs):
        grad = x.T @ (softmax(x @ w) - targets) / len(x)
        w -= lr * (grad + decay * w)
    return w


def fingerprint(weights, config):
    h = hashlib.sha256(config.encode())
    h.update(np.round(weights, 4).tobytes())
    return h.hexdigest()[:10]


KEYWORDS = [
    ("safety_risk", ["dog", "threat", "weapon", "unsafe"]),
    ("damaged_parcel", ["crush", "damage", "broken", "torn", "leak"]),
    ("access_blocked", ["gate", "locked", "access", "buzzer"]),
    ("nobody_to_receive", ["closed", "nobody", "no one", "no answer"]),
    ("address_problem", ["address", "unit", "apartment", "pin"]),
    ("missing_or_missorted", ["missing", "not on", "another route"]),
    ("weather_or_road", ["flood", "road", "ice", "snow"]),
]


def keyword_rules(text):
    t = clean(text)
    for label, words in KEYWORDS:
        if any(w in t for w in words):
            return label
    return "delivered_ok"


def large_model(text, truth, slice_name=""):
    """Stand-in for a large hosted model: mostly right, deterministic, with a fixed error rate.

    Returns a probability row so the small model can be distilled from it.
    """
    h = zlib.crc32(clean(text).encode())
    miss_in = {"shorthand": 6, "two problems": 6, "drift": 9}.get(slice_name, 22)
    top = LABELS.index(truth)
    second = (top + 1 + h % (len(LABELS) - 1)) % len(LABELS)
    if h % miss_in == 0:
        top, second = second, top
    row = np.full(len(LABELS), 0.01, dtype=np.float32)
    row[top] = 0.80
    row[second] = 0.14
    return row / row.sum()


SAFETY = re.compile(r"\b(threat\w*|weapon|gun|knife|bit|bite|attack\w*|following|unsafe)\b|(loose|aggressive) dog|dog loose")


def safety_guard(text):
    t = clean(text)
    return bool(SAFETY.search(t)) and not re.search(r"\b(not|no) (dog )?(loose|unsafe|threat)", t)
