"""Blocking, deterministic rules, then a weighted probabilistic score; union-find turns linked pairs into clusters."""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import combinations

from .synth import Record

LEGAL = re.compile(r"\b(inc|llc|ltd|corp)\b")


def norm(text: str | None) -> str:
    cleaned = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower())
    return " ".join(LEGAL.sub(" ", cleaned).split())


def similarity(a: str | None, b: str | None) -> float:
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


# (agree weight, disagree weight) per field, in the Fellegi-Sunter sense: log-odds added to the score.
WEIGHTS = {
    "company": {"name": (5.0, -4.0), "domain": (4.0, -4.0), "city": (1.5, -1.5), "phone": (4.0, -1.0),
                "industry": (0.5, -0.5)},
    "person": {"name": (4.0, -4.0), "email": (6.0, -3.0), "city": (1.0, -0.5), "phone": (4.0, -1.0),
               "employer": (3.0, -2.0)},
}


@dataclass(frozen=True)
class Pair:
    a: str
    b: str
    kind: str
    score: float
    rule: str | None
    evidence: tuple[tuple[str, str, float], ...]


def _compare(field: str, a: str, b: str) -> tuple[str, float]:
    """Return (label, share of agreement) where 1 is full agreement and -1 full disagreement."""
    if field == "name":
        first, second = norm(a).split(), norm(b).split()
        s = similarity(a, b)
        if s >= 0.88:
            return "agrees", 1.0
        if first and second and (set(first) < set(second) or set(second) < set(first)):
            return "close", 0.5
        if first and second and (first[0] == second[0] or first[-1] == second[-1]) and s >= 0.6:
            return "close", 0.5
        return "differs", -1.0
    if field == "employer":
        return ("agrees", 1.0) if similarity(a, b) >= 0.8 else ("differs", -1.0)
    return ("agrees", 1.0) if norm(a) == norm(b) else ("differs", -1.0)


def score_pair(a: Record, b: Record, shared_domain_guard: bool) -> Pair:
    total, evidence = 0.0, []
    for field, (up, down) in WEIGHTS[a.kind].items():
        x, y = a.values.get(field), b.values.get(field)
        if not x or not y:
            continue
        label, share = _compare(field, x, y)
        weight = share * up if share > 0 else -share * down
        total += weight
        evidence.append((field, label, round(weight, 1)))
    rule = None
    key = "domain" if a.kind == "company" else "email"
    if a.values.get(key) and norm(a.values.get(key)) == norm(b.values.get(key)):
        if a.kind == "person" or not shared_domain_guard:
            rule = f"same {key}"
        elif similarity(a.values["name"], b.values["name"]) >= 0.8:
            rule = "same domain and name"
    return Pair(a.id, b.id, a.kind, round(total, 1), rule, tuple(evidence))


def veto(a: Record, b: Record) -> bool:
    """Two company records that give both a different phone and a different city are different companies."""
    return a.kind == "company" and all(
        a.values.get(f) and b.values.get(f) and norm(a.values[f]) != norm(b.values[f]) for f in ("phone", "city")
    )


def _blocks(record: Record) -> set[str]:
    words = norm(record.values.get("name")).split() or [""]
    keys = {f"n:{words[0][:4]}"} if record.kind == "company" else {f"n:{words[-1][:4]}"}
    for field in ("domain", "email", "phone"):
        if record.values.get(field):
            keys.add(f"{field}:{norm(record.values[field])}")
    return {f"{record.kind}|{k}" for k in keys}


def candidate_pairs(records: list[Record], shared_domain_guard: bool) -> list[Pair]:
    blocks: dict[str, list[Record]] = {}
    for record in records:
        for key in _blocks(record):
            blocks.setdefault(key, []).append(record)
    seen: dict[tuple[str, str], Pair] = {}
    for members in blocks.values():
        for a, b in combinations(sorted(members, key=lambda r: r.id), 2):
            if (a.id, b.id) not in seen:
                seen[(a.id, b.id)] = score_pair(a, b, shared_domain_guard)
    return list(seen.values())


def cluster(
    records: list[Record],
    pairs: list[Pair],
    threshold: float,
    decisions: dict[tuple[str, str], bool],
    vetoes: set[tuple[str, str]] = frozenset(),
) -> dict:
    """Map record id to the lowest record id of its cluster. A person's "different" decision is never linked over."""
    parent = {r.id: r.id for r in records}
    members = {r.id: {r.id} for r in records}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    apart = {k for k, same in decisions.items() if not same} | (set(vetoes) - {k for k, v in decisions.items() if v})
    linked = [p for p in pairs if decisions.get((p.a, p.b), p.rule is not None or p.score >= threshold)]
    linked.sort(key=lambda p: (not decisions.get((p.a, p.b), False), p.rule is None, -p.score, p.a, p.b))
    for p in linked:
        x, y = find(p.a), find(p.b)
        if x == y:
            continue
        joined = members[x] | members[y]
        if any((a, b) in apart for a, b in combinations(sorted(joined), 2)):
            continue
        keep, drop = sorted((x, y))
        parent[drop] = keep
        members[keep] = joined
    return {r.id: find(r.id) for r in records}
