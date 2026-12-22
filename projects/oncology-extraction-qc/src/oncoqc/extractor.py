"""Rule-based extractor under test. Every value it returns carries document, page and character span."""

import re
from dataclasses import dataclass

from .synth import Patient

VERSIONS = {"current": "Current release", "candidate": "Candidate fix"}
FIELDS = {
    "diagnosis": "Primary diagnosis",
    "stage_group": "Stage group",
    "HER2": "HER2 status",
    "EGFR": "EGFR status",
    "KRAS": "KRAS status",
    "ecog": "ECOG",
    "first_therapy": "First therapy",
}
CRITICAL = {"diagnosis", "stage_group", "HER2", "EGFR", "KRAS"}


@dataclass
class Hit:
    value: str
    doc_id: str
    page: int
    start: int
    end: int


def _search(p: Patient, pattern: str, flags: int = 0):
    for doc in p.documents:
        for number, text in enumerate(doc.pages, 1):
            for m in re.finditer(pattern, text, flags):
                yield m, doc.doc_id, number


def _hit(value: str, m: re.Match, doc_id: str, page: int) -> Hit:
    return Hit(value, doc_id, page, m.start(), m.end())


def _diagnosis(p: Patient) -> Hit | None:
    for pattern, value in (
        (r"carcinoma of the (left|right) breast", "Breast cancer"),
        (r"of the lung|lung carcinoma", "Non-small cell lung cancer"),
        (r"of the (sigmoid colon|rectum)", "Colorectal cancer"),
    ):
        for m, d, n in _search(p, pattern):
            return _hit(value, m, d, n)
    return None


def _stage(p: Patient, version: str) -> Hit | None:
    hits = [_hit(m[1], m, d, n) for m, d, n in _search(p, r"[Ss]tage (IV|III[AB]|II[AB]|IA)\b")]
    if version == "candidate":
        for m, d, n in _search(p, r"stg grp ([1-4])([AB]?)"):
            hits.append(_hit({"1": "I", "2": "II", "3": "III", "4": "IV"}[m[1]] + m[2], m, d, n))
        # Taking the last mention fixes clinical-then-pathologic notes and breaks prior-history notes.
        return hits[-1] if hits else None
    return hits[0] if hits else None


def _marker(p: Patient, name: str, version: str) -> Hit | None:
    for m, d, n in _search(p, rf"{name}[^\n]*"):
        line = m[0]
        negated = re.search(r"wild type|no .*mutation|\(negative\)|\b0 \(", line)
        if version == "candidate":
            negated = negated or "not amplified" in line or re.search(r"[Nn]o " + name, m.string)
        elif name == "EGFR" and "no EGFR" in m.string:
            negated = False
        positive = re.search(r"3\+|2\+|deletion|mutation", line)
        if negated:
            return _hit("Negative", m, d, n)
        if positive:
            return _hit("Positive", m, d, n)
    return None


def _ecog(p: Patient, version: str) -> Hit | None:
    for m, d, n in _search(p, r"ECOG ([0-4])"):
        return _hit(m[1], m, d, n)
    if version == "candidate":
        for m, d, n in _search(p, r"Karnofsky (\d+)"):
            return _hit(str((100 - int(m[1])) // 20), m, d, n)
    return None


def _therapy(p: Patient, version: str) -> Hit | None:
    drugs = r"(trastuzumab|letrozole|paclitaxel|osimertinib|pembrolizumab|carboplatin|FOLFOX|capecitabine|bevacizumab)"
    pattern = rf"Started {drugs}" if version == "candidate" else drugs
    for m, d, n in _search(p, pattern):
        return _hit(m[1], m, d, n)
    return None


def extract(p: Patient, version: str) -> dict[str, Hit]:
    found = {
        "diagnosis": _diagnosis(p),
        "stage_group": _stage(p, version),
        "ecog": _ecog(p, version),
        "first_therapy": _therapy(p, version),
    }
    for name in ("HER2", "EGFR", "KRAS"):
        found[name] = _marker(p, name, version)
    return {k: v for k, v in found.items() if v}
