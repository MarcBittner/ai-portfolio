"""Offline stand-ins for four prompt versions: each flag mirrors one instruction added to the prompt text."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .catalog import CODES, EXCLUSIVE

NEG = re.compile(r"\b(declin|refus|defer|postpon|unable to|not today)", re.I)
PLAN = re.compile(r"\b(recommend|schedul|advis|referr|will\b|plan(ned|s)?\b|next (week|visit|recall)|due at)", re.I)
HIST = re.compile(r"\b(previous|prior|existing|history of|intact)\b", re.I)
SURFACE = re.compile(r"mesi|dist|occlus|bucc|facial|lingual|incisal", re.I)
RANGE = re.compile(r"#(\d+)\s+through\s+#(\d+)")
SINGLE = re.compile(r"#(\d+)")
SURGICAL = re.compile(r"impacted|flap|sectioned|bone removed|surgical", re.I)

FAMILY = {"D0120": "exam", "D0140": "exam", "D0150": "exam", "D4341": "srp", "D4342": "srp", "D2391": "composite",
          "D2392": "composite", "D2393": "composite", "D7140": "extraction", "D7210": "extraction"}
CUES = {"exam": r"\b(evaluation|exam)\b", "D0274": r"bitewing", "D0210": r"full[- ]mouth", "D1110": r"prophylaxis|routine cleaning",
        "D1206": r"fluoride", "srp": r"scaling and root planing", "composite": r"composite", "D2740": r"\bcrown\b",
        "D3330": r"root canal", "extraction": r"extract", "D9110": r"palliative"}


@dataclass(frozen=True)
class Version:
    id: str
    negation: bool
    planned: bool
    history: bool
    variants: bool
    surfaces: bool
    teeth: bool
    summary: str


VERSIONS: dict[str, Version] = {v.id: v for v in [
    Version("v1", False, False, False, False, False, False, "First prompt: map any mention to one code per procedure."),
    Version("v2", True, False, True, True, True, False,
            "Production prompt: skip declined and historical mentions; choose evaluation, composite and extraction variants."),
    Version("v3", True, True, True, True, True, True,
            "Candidate: adds planned-versus-performed handling and root-planing tooth counts."),
    Version("v4", False, False, True, True, True, True,
            "Candidate tuned for recall: code every procedure named, declined or not; counts teeth and surfaces."),
]}
PRODUCTION_DEFAULT = "v2"


def family_of(code: str) -> str:
    return FAMILY.get(code, code)


def teeth_count(s: str) -> int:
    n = sum(int(b) - int(a) + 1 for a, b in RANGE.findall(s))
    return n + len(SINGLE.findall(RANGE.sub("", s)))


def _resolve(family: str, s: str, v: Version) -> str:
    low = s.lower()
    if family == "exam":
        if not v.variants:
            return "D0120"
        if "comprehensive" in low:
            return "D0150"
        return "D0140" if re.search(r"limited|problem-focused|emergency", low) else "D0120"
    if family == "srp":
        return "D4342" if v.teeth and teeth_count(s) <= 3 else "D4341"
    if family == "composite":
        n = len(set(m.lower() for m in SURFACE.findall(s))) if v.surfaces else 1
        return "D2391" if n <= 1 else "D2392" if n == 2 else "D2393"
    if family == "extraction":
        return "D7210" if v.variants and SURGICAL.search(s) else "D7140"
    return family


def mentions(s: str) -> list[str]:
    return [fam for fam, pat in CUES.items() if re.search(pat, s, re.I)]


def validate(codes: list[dict]) -> tuple[list[dict], list[dict]]:
    held, drop = [], set()
    present = {c["code"] for c in codes}
    for group, reason in EXCLUSIVE:
        hit = present & group
        if len(hit) > 1 and not (hit & drop):
            held.append({"codes": sorted(hit), "reason": reason})
            drop |= hit
    return [c for c in codes if c["code"] not in drop], held


def extract(sentences: list[str], version: str) -> dict:
    v = VERSIONS[version]
    found: dict[str, dict] = {}
    for i, s in enumerate(sentences):
        if (v.negation and NEG.search(s)) or (v.planned and PLAN.search(s)) or (v.history and HIST.search(s)):
            continue
        for fam in mentions(s):
            code = _resolve(fam, s, v)
            found.setdefault(code, {"code": code, "sentence_idx": i, "sentence": s})
    kept, held = validate(sorted(found.values(), key=lambda c: c["sentence_idx"]))
    return {"codes": kept, "held": held, "source": f"offline rule extractor standing in for prompt {version}"}


assert all(c in CODES for c in FAMILY)
