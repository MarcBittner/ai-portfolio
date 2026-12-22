"""The judge: a small PyTorch network over grounding features, temperature-calibrated per rubric line."""

import threading
import zlib
from functools import lru_cache

import torch

from .world import RUBRIC, db, eval_set, roll, tokens

torch.set_num_threads(1)
BUCKETS = 48
STRUCTURED = 8
_lock = threading.Lock()


def features(a: dict) -> list[float]:
    src = a["source"]
    best, cited = db().execute(
        "SELECT MAX(lift), MAX(CASE WHEN message = ? THEN lift END) FROM result WHERE wave = 2 AND issue = ? AND audience = ?",
        (a["message"], a["issue"], a["audience"]),
    ).fetchone()
    gap = abs(a["figure"] - src["lift"])
    x = [
        float(gap < 0.05),
        min(gap, 2.0),
        float(a["named"] == src["audience"]),
        float(a["named"] == a["audience"]),
        float(src["audience"] == a["audience"]),
        float(src["issue"] == a["issue"]),
        float(src["wave"] == 2),
        float(cited == best),
    ]
    bag = [0.0] * BUCKETS
    body = a["text"].rsplit("[", 1)[0].replace(a["message"], " ").replace(a["named"], " ")
    words = [t for t in tokens(body) if t.isalpha()]
    for t in words:
        bag[zlib.crc32(t.encode()) % BUCKETS] = 1.0
    return x + bag


def _forward(p, x):
    w1, b1, w2, b2, skip = p
    return torch.relu(x @ w1 + b1) @ w2 + b2 + x @ skip


def _fit(x, y, steps=350):
    gen = torch.Generator().manual_seed(7)
    d = x.shape[1]
    p = [
        torch.randn(d, 12, generator=gen) * 0.1,
        torch.zeros(12),
        torch.randn(12, 3, generator=gen) * 0.1,
        torch.zeros(3),
        torch.zeros(d, 3),
    ]
    for t in p:
        t.requires_grad_(True)
    vel = [torch.zeros_like(t) for t in p]
    for _ in range(steps):
        loss = torch.nn.functional.binary_cross_entropy_with_logits(_forward(p, x), y)
        loss = loss + 0.002 * sum((t * t).sum() for t in (p[0], p[2], p[4]))
        grads = torch.autograd.grad(loss, p)
        with torch.no_grad():
            for t, v, g in zip(p, vel, grads):
                v.mul_(0.9).add_(g)
                t.sub_(0.1 * v)
    return [t.detach() for t in p]


def _temperatures(logits, y):
    grid = torch.linspace(0.4, 5.0, 93)
    out = []
    for j in range(3):
        nll = [float(torch.nn.functional.binary_cross_entropy_with_logits(logits[:, j] / t, y[:, j])) for t in grid]
        out.append(float(grid[nll.index(min(nll))]))
    return torch.tensor(out)


def _tensor(items, labels):
    x = torch.tensor([features(a) for a in items], dtype=torch.float32)
    y = torch.tensor([[float(lab[d]) for d in RUBRIC] for lab in labels], dtype=torch.float32)
    return x, y


def candidate_pool() -> list[dict]:
    """Model B answers that may be labelled for training; the held-out test questions are excluded."""
    items = [a for a in eval_set("b") if a["split"] != "test"]
    return sorted(items, key=lambda a: roll("pool", a["id"]))


@lru_cache(maxsize=64)
def train(b_labels: int = 0, mine: tuple = ()):
    with _lock:
        by_id = {a["id"]: a for w in "ab" for a in eval_set(w)}
        own = {i: dict(zip(RUBRIC, v)) for i, *v in mine if i in by_id}
        items = [a for a in eval_set("a") if a["split"] == "train" and a["id"] not in own]
        items += [a for a in candidate_pool()[:b_labels] if a["id"] not in own]
        labels = [a["label"] for a in items]
        # A person's label is repeated so that it outweighs one simulated majority vote.
        for i, lab in own.items():
            items += [by_id[i]] * 3
            labels += [lab] * 3
        x, y = _tensor(items, labels)
        params = _fit(x, y)
        cal = [a for a in eval_set("a") if a["split"] == "calibrate" and a["id"] not in own]
        cal += [a for a in candidate_pool()[:b_labels] if a["split"] == "calibrate" and a["id"] not in own]
        cx, cy = _tensor(cal, [a["label"] for a in cal])
        temps = _temperatures(_forward(params, cx), cy)
        return params, temps, len(items)


def score(model, answers, calibrated=True) -> list[dict]:
    params, temps, _ = model
    x = torch.tensor([features(a) for a in answers], dtype=torch.float32)
    probs = torch.sigmoid(_forward(params, x) / (temps if calibrated else 1.0))
    return [dict(zip(RUBRIC, row)) for row in probs.tolist()]
