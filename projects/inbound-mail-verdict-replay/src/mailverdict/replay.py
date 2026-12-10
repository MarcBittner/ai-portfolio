"""Score the labelled set and report what was caught and what was wrongly stopped, per class."""

import time
from functools import lru_cache

from mailverdict import data, engine

MODES = {
    "all": ("history", "infrastructure", "content"),
    "content": ("content",),
    "history": ("history", "infrastructure"),
}


@lru_cache(maxsize=64)
def _scores(version: str, mode: str) -> tuple[tuple[str, bool, int], ...]:
    return tuple((m["kind"], m["attack"], engine.score(m, version, MODES[mode])["score"]) for m in data.replay_set())


def run(version: str = "current", mode: str = "all", threshold: int = engine.HOLD_AT) -> dict:
    rows = _scores(version, mode)
    tp = sum(1 for _, bad, s in rows if bad and s >= threshold)
    fp = sum(1 for _, bad, s in rows if not bad and s >= threshold)
    attacks = sum(1 for _, bad, _ in rows if bad)
    benign = len(rows) - attacks
    classes = []
    for kind, (bad, _, label) in data.KINDS.items():
        mine = [s for k, _, s in rows if k == kind]
        classes.append({"kind": kind, "label": label, "attack": bad, "stopped": sum(1 for s in mine if s >= threshold), "total": len(mine)})
    return {"version": version, "mode": mode, "threshold": threshold, "messages": len(rows), "attacks": attacks, "benign": benign,
            "caught": tp, "missed": attacks - tp, "wrongly_stopped": fp,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None, "recall": round(tp / attacks, 3), "classes": classes}


def latency_ms() -> float:
    sample = data.replay_set()
    t = time.perf_counter()
    for m in sample:
        engine.score(m)
    return round((time.perf_counter() - t) * 1000 / len(sample), 3)


def gate(candidate: str, threshold: int = engine.HOLD_AT) -> dict:
    """A candidate ships only if no attack class is caught less often and no more good mail is stopped."""
    base, new = run("current", "all", threshold), run(candidate, "all", threshold)
    reasons = []
    for b, n in zip(base["classes"], new["classes"], strict=True):
        if b["attack"] and n["stopped"] < b["stopped"]:
            reasons.append(f"{b['label']}: catches {n['stopped']} of {n['total']}, was {b['stopped']}")
        if not b["attack"] and n["stopped"] > b["stopped"]:
            reasons.append(f"{b['label']}: wrongly stops {n['stopped']} of {n['total']}, was {b['stopped']}")
    return {"candidate": candidate, "label": engine.VERSIONS[candidate]["label"], "ship": not reasons, "reasons": reasons, "current": base, "new": new}
