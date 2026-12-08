"""Pure-Python metrics."""

from collections import Counter

from .rulebook import ELIGIBLE, LABELS, LMN


def confusion(gold: list[str], pred: list[str]) -> dict[str, dict[str, int]]:
    c = Counter(zip(gold, pred, strict=True))
    return {g: {p: c[(g, p)] for p in LABELS} for g in LABELS}


def per_class(conf: dict[str, dict[str, int]]) -> dict[str, dict[str, float]]:
    out = {}
    for lab in LABELS:
        tp = conf[lab][lab]
        fp = sum(conf[g][lab] for g in LABELS) - tp
        fn = sum(conf[lab].values()) - tp
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        out[lab] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
                    "support": tp + fn}
    return out


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    if not n:
        return 0.0
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 4)


def approves(label: str) -> bool:
    return label in (ELIGIBLE, LMN)
