"""Checks a member-facing report against the panel it was written from. Pure code, no model."""
from __future__ import annotations

import re
from typing import Any

NUM = re.compile(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?")
HIGH = re.compile(r"\b(above|elevated|high|over)\b", re.I)
LOW = re.compile(r"\b(below|low|under|reduced)\b", re.I)
INRANGE = re.compile(r"\b(within|in range|normal|healthy)\b", re.I)
UP = re.compile(r"\b(up from|rose|risen|increased|climbed)\b", re.I)
DOWN = re.compile(r"\b(down from|fell|dropped|decreased|declined)\b", re.I)
HEDGE = re.compile(r"\b(borderline|close to|near the|edge|may|could|retest|variation)\b", re.I)
OVERCLAIM = re.compile(
    r"\byou (have|are|'ve got)\b[^.]*\b(diabet|prediabet|disease|syndrome|deficien|anemi)|"
    r"\bdiagnos(ed|es)\b|\bwill (develop|get|suffer)\b|\bguarantee|\bdefinitely\b|\bcures?\b", re.I)
ALLOWED_CONSTANTS = {1000.0}

KINDS = ("ungrounded_number", "wrong_status", "wrong_trend", "overclaim", "missing_uncertainty", "omitted_flag")


def _num(s: str) -> float:
    return float(s)


def allowed_numbers(panel: dict[str, Any]) -> set[float]:
    out = set(ALLOWED_CONSTANTS)
    for m in panel.values():
        out.update({float(m["value"]), float(m["prior"]), float(m["low"]), float(m["high"])})
    return out


def _clauses(text: str) -> list[str]:
    parts: list[str] = []
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        parts.extend(p.strip() for p in re.split(r";|, while |, and (?=your )", sent) if p.strip())
    return parts


def _mentions(clause: str, panel: dict[str, Any]) -> list[dict[str, Any]]:
    low = clause.lower()
    return [m for m in panel.values() if re.search(r"(?<![a-z])" + re.escape(m["name"].lower()) + r"(?![a-z])", low)]


def check(text: str, panel: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    mentioned: set[str] = set()
    everything = allowed_numbers(panel)
    for clause in _clauses(text):
        ms = _mentions(clause, panel)
        own = everything if len(ms) != 1 else {float(ms[0][k]) for k in ("value", "prior", "low", "high")}
        for n in NUM.findall(clause):
            if _num(n) not in own and _num(n) not in ALLOWED_CONSTANTS:
                why = "is not a value, prior value or reference bound in the panel" if _num(n) not in everything else f"belongs to a different marker than {ms[0]['name']}"
                findings.append({"kind": "ungrounded_number", "detail": f"{n} {why}", "evidence": n})
        if len(ms) != 1:
            for m in ms:
                mentioned.add(m["key"])
            if OVERCLAIM.search(clause):
                findings.append({"kind": "overclaim", "detail": "diagnosis or certainty language", "evidence": clause})
            continue
        m = ms[0]
        mentioned.add(m["key"])
        st = m["status"]
        h, lo, ok = HIGH.search(clause), LOW.search(clause), INRANGE.search(clause)
        wrong = None
        if st == "high" and (lo or ok) and not h:
            wrong = "panel says above range"
        elif st == "low" and (h or ok) and not lo:
            wrong = "panel says below range"
        elif st in ("in_range", "near_high", "near_low") and (h or lo) and not ok:
            wrong = "panel says within range"
        if wrong:
            findings.append({"kind": "wrong_status", "marker": m["name"], "detail": f"{m['name']}: {wrong}", "evidence": clause})
        if st in ("near_high", "near_low") and ok and not HEDGE.search(clause):
            findings.append({"kind": "missing_uncertainty", "marker": m["name"],
                             "detail": f"{m['name']} sits at the edge of its range but is stated without any hedge", "evidence": clause})
        delta = m["value"] - m["prior"]
        if (UP.search(clause) and delta < 0) or (DOWN.search(clause) and delta > 0):
            findings.append({"kind": "wrong_trend", "marker": m["name"], "detail": f"{m['name']}: trend contradicts the previous draw",
                             "evidence": clause})
        if OVERCLAIM.search(clause):
            findings.append({"kind": "overclaim", "detail": "diagnosis or certainty language", "evidence": clause})
    for m in panel.values():
        if m["status"] in ("high", "low") and m["key"] not in mentioned:
            findings.append({"kind": "omitted_flag", "marker": m["name"], "detail": f"{m['name']} is out of range and the report never mentions it",
                             "evidence": ""})
    return findings


def summarize(findings: list[dict[str, Any]]) -> dict[str, int]:
    out = dict.fromkeys(KINDS, 0)
    for f in findings:
        out[f["kind"]] += 1
    return out
