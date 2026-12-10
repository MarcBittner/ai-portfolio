"""Labelled synthetic photo pairs: a clean first photo and a follow-up taken in imperfect conditions."""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache

from .images import Shot
from .vision import PRODUCTION, VERSIONS, analyse

CLASSES = ("stable", "redder", "new_spot", "unusable")
_FOLLOW = {
    "stable": [dict(), dict(light=0.8), dict(light=1.08), dict(warmth=1.0), dict(warmth=0.7, light=0.9),
               dict(blur=1), dict(redness=0.19), dict(warmth=1.0, light=1.05)],
    "redder": [dict(redness=0.45), dict(redness=0.55), dict(redness=0.7), dict(redness=0.5, light=0.8),
               dict(redness=0.55, warmth=0.8), dict(redness=0.8), dict(redness=0.45, blur=1),
               dict(redness=0.6, light=1.08)],
    "new_spot": [dict(spot=0.4), dict(spot=0.55), dict(spot=0.7), dict(spot=0.9), dict(spot=0.55, light=0.75),
                 dict(spot=0.4, light=0.8), dict(spot=0.6, warmth=1.0), dict(spot=0.7, redness=0.5)],
    "unusable": [dict(light=0.35), dict(light=0.45), dict(light=0.5), dict(light=1.45), dict(light=1.55),
                 dict(blur=5), dict(blur=6), dict(light=0.4, blur=2)],
}


def cases() -> list[dict]:
    out = []
    for i, label in enumerate(CLASSES):
        for j, change in enumerate(_FOLLOW[label]):
            seed = 100 + i * 20 + j
            out.append({"id": f"{label}-{j + 1}", "label": label, "base": Shot(redness=0.15, seed=seed % 5 + 1),
                        "follow": Shot(**{"redness": 0.15, **change, "seed": seed})})
    return out


def predict(base: Shot, follow: Shot, version: str) -> str:
    now, first = analyse(follow, version), analyse(base, version)
    if not now["usable"]:
        return "unusable"
    if now["opacity"] - first["opacity"] >= 1.0:
        return "new_spot"
    if now["redness"] - first["redness"] >= 4.0:
        return "redder"
    return "stable"


def score(version: str) -> dict:
    per = {c: {"n": 0, "right": 0} for c in CLASSES}
    misses = []
    for c in cases():
        got = predict(c["base"], c["follow"], version)
        per[c["label"]]["n"] += 1
        per[c["label"]]["right"] += got == c["label"]
        if got != c["label"]:
            misses.append({"id": c["id"], "expected": c["label"], "got": got})
    return {"version": version, "classes": per, "misses": misses}


def gate(s: dict) -> list[str]:
    """Reasons a pipeline version may not ship."""
    k = s["classes"]
    reasons = []
    spot = k["new_spot"]
    if spot["right"] < spot["n"]:
        reasons.append(f"misses {spot['n'] - spot['right']} of {spot['n']} new spots on the cornea")
    alarms = k["stable"]["n"] - k["stable"]["right"]
    if alarms > 1:
        reasons.append(f"{alarms} of {k['stable']['n']} unchanged eyes raise a false alarm")
    bad = k["unusable"]["n"] - k["unusable"]["right"]
    if bad > 1:
        reasons.append(f"reads {bad} of {k['unusable']['n']} unusable photos as if they were fine")
    if k["redder"]["right"] < k["redder"]["n"] - 1:
        reasons.append(f"misses {k['redder']['n'] - k['redder']['right']} of {k['redder']['n']} redder eyes")
    return reasons


@lru_cache(maxsize=1)
def report() -> dict:
    versions = []
    for v in VERSIONS:
        s = score(v)
        s["blocked_because"] = gate(s)
        versions.append(s)
    digest = hashlib.sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()[:12]
    return {"production": PRODUCTION, "n": len(cases()), "digest": digest, "versions": versions}
