"""Detection, failure-mode classification and work-order retrieval, each with a simple baseline."""
import math
import re
from collections import Counter
from functools import lru_cache
from statistics import median

import numpy as np

from . import data


def features(rows: list[tuple]) -> tuple[list[float], list[float]]:
    """Returns (change against the machine's own first 14 days, last 24 hour medians)."""
    before, last = rows[:data.BASELINE_HOURS], rows[-24:]
    base = [median(r[i] for r in before) for i in range(3)]
    now = [median(r[i] for r in last) for i in range(3)]
    change = [now[0] / base[0] - 1, now[1] - base[1], now[2] / base[2] - 1]
    return change, now


def fixed_limits(change, now) -> bool:
    return now[0] > 7.1 or now[1] > 80


def own_baseline(change, now) -> bool:
    return change[0] > 0.12 or change[1] > 4 or change[2] > 0.11


def sensitive(change, now) -> bool:
    return change[0] > 0.03 or change[1] > 1.5 or change[2] > 0.04


def rules(change, now) -> tuple[str, float]:
    vib, temp, cur = change
    if vib > 0.3:
        return "bearing_wear", 1.0
    if temp > 6:
        return "lubrication_loss", 1.0
    return "overload" if cur > 0.1 else "bearing_wear", 1.0


def _x(change) -> list[float]:
    return [change[0] * 3, change[1] / 6, change[2] * 8, 1.0]


@lru_cache(maxsize=1)
def weights() -> np.ndarray:
    train = [(features(rows)[0], mode) for _, rows, mode in data.cases(seed=11, n=360) if mode != "normal"]
    x = np.array([_x(c) for c, _ in train])
    classes = data.MODES[1:]
    y = np.eye(len(classes))[[classes.index(m) for _, m in train]]
    w = np.zeros((x.shape[1], len(classes)))
    for _ in range(1500):
        w -= 0.3 * (x.T @ (_softmax(x @ w) - y) / len(x) + 0.001 * w)
    return w


def _softmax(z: np.ndarray) -> np.ndarray:
    e = np.exp(z - z.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def trained(change, now) -> tuple[str, float]:
    p = _softmax(np.array(_x(change)) @ weights())
    i = int(p.argmax())
    return data.MODES[1:][i], float(p[i])


def symptoms(change) -> str:
    words = []
    if change[0] > 0.12:
        words.append("vibration high noisy")
    if change[1] > 4:
        words.append("running hot temperature high")
    if change[2] > 0.11:
        words.append("motor amps current high")
    return " ".join(words) or "inspection"


def _grams(text: str) -> Counter:
    grams = Counter()
    for word in re.findall(r"[a-z]+", text.lower()):
        padded = f" {word} "
        grams.update(padded[i:i + 3] for i in range(len(padded) - 2))
    return grams


def vector_rank(query: str, docs: dict[str, str]) -> list[str]:
    counted = {k: _grams(v) for k, v in docs.items()}
    df = Counter(g for c in counted.values() for g in c)

    def vec(c: Counter) -> dict:
        v = {g: n * math.log(1 + len(docs) / (1 + df[g])) for g, n in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        return {g: x / norm for g, x in v.items()}

    q = vec(_grams(query))
    score = {k: sum(w * q.get(g, 0) for g, w in vec(c).items()) for k, c in counted.items()}
    return [k for k in sorted(score, key=lambda k: (-score[k], k)) if score[k] > 0]


def fuse(*rankings: list[str]) -> list[str]:
    score: Counter = Counter()
    for ranking in rankings:
        for i, key in enumerate(ranking):
            score[key] += 1 / (60 + i)
    return sorted(score, key=lambda k: (-score[k], k))


_V2 = {"detect": own_baseline, "classify": trained, "search": "keyword"}
VERSIONS = {
    "v1": {"name": "Fixed limits and hand rules", "detect": fixed_limits, "classify": rules, "search": "keyword"},
    "v2": {"name": "Own-machine baseline and trained classifier", **_V2},
    "v3": {"name": "v2 plus character-vector search", **_V2, "search": "hybrid"},
    "v4": {"name": "v2 with a more sensitive alert setting", **_V2, "detect": sensitive},
}
