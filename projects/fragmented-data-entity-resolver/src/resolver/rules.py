"""Deterministic pair comparison and rule engine over tokens only."""
from __future__ import annotations

from dataclasses import dataclass

from resolver.tokens import Tokens, dice

MERGE, NO_MATCH, REVIEW = "merge", "no_match", "review"
FIELDS = ("email", "phone", "dob", "first", "last", "address")


@dataclass(frozen=True)
class Pair:
    a: str
    b: str
    feats: dict[str, float | None]
    decision: str
    rule: str
    score: float


def features(x: Tokens, y: Tokens) -> dict[str, float | None]:
    return {
        "email": None if not (x.email and y.email) else float(x.email == y.email),
        "phone": None if not (x.phone and y.phone) else float(x.phone == y.phone),
        "dob": None if not (x.dob and y.dob) else float(bool(x.dob & y.dob)),
        "first": round(dice(x.first, y.first), 3),
        "last": round(dice(x.last, y.last), 3),
        "address": None if not (x.addr and y.addr) else round(dice(x.addr, y.addr), 3),
    }


WEIGHTS = {"email": 0.20, "phone": 0.15, "dob": 0.20, "first": 0.15, "last": 0.15, "address": 0.15}


def score(f: dict[str, float | None]) -> float:
    have = {k: v for k, v in f.items() if v is not None}
    return round(sum(WEIGHTS[k] * v for k, v in have.items()) / sum(WEIGHTS[k] for k in have), 3)


def decide(f: dict[str, float | None]) -> tuple[str, str]:
    e, p, d, fi, la = f["email"], f["phone"], f["dob"], f["first"], f["last"]
    if la >= 0.6 and fi < 0.5 and not e:
        return NO_MATCH, "V2 same family name, different given name"
    if d == 0.0 and not e and not p:
        return NO_MATCH, "V1 date of birth conflicts, nothing corroborates"
    if e == 1.0 and fi >= 0.6 and la >= 0.6:
        return MERGE, "R1 shared email token + name"
    if p == 1.0 and d == 1.0 and la >= 0.6:
        return MERGE, "R2 shared phone + date-of-birth token + surname"
    if p == 1.0 and fi >= 0.8 and la >= 0.8:
        return MERGE, "R4 shared phone token + both names"
    if d == 1.0 and fi >= 0.8 and la >= 0.8:
        return MERGE, "R3 date-of-birth token + both names"
    if score(f) >= 0.55 and (e == 1.0 or p == 1.0 or d == 1.0 or la >= 0.8):
        return REVIEW, "G1 partial agreement, needs a decision"
    return NO_MATCH, "N1 weak agreement"


def compare(x: Tokens, y: Tokens) -> Pair:
    f = features(x, y)
    dec, rule = decide(f)
    a, b = sorted((x.id, y.id))
    return Pair(a, b, f, dec, rule, score(f))


def candidates(toks: list[Tokens]) -> set[tuple[int, int]]:
    index: dict[str, list[int]] = {}
    for i, t in enumerate(toks):
        keys = [*(k for k in (t.email, t.phone) if k), *t.dob, *t.last_blocks]
        for k in keys:
            index.setdefault(k, []).append(i)
    out = set()
    for ids in index.values():
        for n, i in enumerate(ids):
            for j in ids[n + 1:]:
                out.add((min(i, j), max(i, j)))
    return out
