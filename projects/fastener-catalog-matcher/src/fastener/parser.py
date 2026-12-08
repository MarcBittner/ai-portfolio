"""Deterministic spec parser for one messy RFQ line. No model involved."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

_FRAC = r"\d+(?:\.\d+)?(?:[ -]\d+/\d+)?|\d+/\d+"
_METRIC = re.compile(r"\bM\s?(\d{1,2})(?:\s*[x×*-]\s*(\d\.\d{1,2}))?(?:\s*[x×*-]\s*(\d{2,3})\b(?!\.\d))?", re.IGNORECASE)
_INCH = re.compile(r"\b(\d+/\d+)\s*(?:\"|in\b|inch\b)?\s*[- ]\s*(\d{1,2})\b(?:\s*(?:UNC|UNF))?", re.IGNORECASE)
_NUMBERED = re.compile(r"(?<![\w/])#(\d{1,2})\s*[- ]\s*(\d{2})\b")
_LEN_X = re.compile(rf"(?:\bx|×|\blong\b|\blength\b|\blen\b)\s*({_FRAC})\s*(mm|\"|in\b|inch(?:es)?\b)?", re.IGNORECASE)
_LEN_MM = re.compile(r"\b(\d{2,3})\s*mm\b", re.IGNORECASE)
_QTY = [re.compile(r"\bqty[:.]?\s*(\d[\d,]*)", re.IGNORECASE), re.compile(r"\b(\d[\d,]*)\s*(?:pcs|pieces|ea|each|units)\b", re.IGNORECASE),
        re.compile(r"^\s*(\d[\d,]*)\s*(?:x\s+)?(?=[A-Za-z#]|\d+/)", re.IGNORECASE)]

_KIND = [("socket", r"socket|\bshcs\b|allen|hex key"), ("washer", r"washer"), ("nut", r"\bnuts?\b"),
         ("hex_bolt", r"hex\s*(?:head)?\s*(?:cap\s*)?(?:bolt|screw)|\bhhcs\b|cap\s*screw|\bbolts?\b|\bscrews?\b")]
_GRADE = [("12.9", r"\b12\.9\b"), ("10.9", r"\b10\.9\b"), ("8.8", r"\b8\.8\b"), ("A2-70", r"\ba2[- ]?70\b"),
          ("A2", r"\ba2\b"), ("18-8", r"\b18[- /]8\b"), ("8", r"\bgr(?:ade|\.)?\s*8\b|\bclass\s*8\b|\bgrade\s*eight\b"),
          ("5", r"\bgr(?:ade|\.)?\s*5\b|\bgrade\s*five\b")]
_FINISH = [("SS", r"stainless|\bss\b|\bsst\b|\b304\b|\b316\b|\ba2\b|\b18[- /]8\b|inox"),
           ("BO", r"black\s*oxide|\bblack\b|\bbo\b"), ("ZN", r"zinc|\bzp\b|\bzn\b|clear\s*zinc|galv"),
           ("PL", r"plain|self[- ]colou?r|bright|uncoated|no finish")]
_NEGATE = re.compile(r"(?:not|no|non)\s+$", re.IGNORECASE)


@dataclass
class Spec:
    qty: int | None = None
    kind: str | None = None
    thread: str | None = None
    pitch: str | None = None
    system: str | None = None
    length: float | None = None
    grade: str | None = None
    finish: str | None = None

    def dict(self) -> dict:
        return asdict(self)


def _num(s: str) -> float:
    s = s.strip()
    m = re.fullmatch(r"(\d+)[ -](\d+)/(\d+)", s)
    if m:
        return int(m[1]) + int(m[2]) / int(m[3])
    m = re.fullmatch(r"(\d+)/(\d+)", s)
    return int(m[1]) / int(m[2]) if m else float(s)


def parse(line: str) -> Spec:
    sp = Spec()
    text = line
    for rx in _QTY:
        m = rx.search(text)
        if m:
            sp.qty = int(m.group(1).replace(",", ""))
            text = text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]
            break
    m = _METRIC.search(text)
    if m:
        sp.system, sp.thread, sp.pitch = "metric", f"M{int(m.group(1))}", m.group(2)
        if m.group(3):
            sp.length = float(m.group(3))
        text = text[:m.start()] + " " + text[m.end():]
    else:
        m = _NUMBERED.search(text)
        if m:
            sp.system, sp.thread = "inch", f"#{m.group(1)}-{m.group(2)}"
            text = text[:m.start()] + " " + text[m.end():]
        else:
            m = _INCH.search(text)
            if m:
                sp.system, sp.thread = "inch", f"{m.group(1)}-{m.group(2)}"
                text = text[:m.start()] + " " + text[m.end():]
    if sp.length is None:
        lm = _LEN_X.search(text) or None
        if lm:
            sp.length = _num(lm.group(1))
            unit = (lm.group(2) or "").lower()
            if unit == "mm":
                sp.system = sp.system or "metric"
            elif unit:
                sp.system = sp.system or "inch"
            text = text[:lm.start()] + " " + text[lm.end():]
        else:
            lm = _LEN_MM.search(text)
            if lm:
                sp.length = float(lm.group(1))
                text = text[:lm.start()] + " " + text[lm.end():]
    low = text.lower()
    for kind, rx in _KIND:
        if re.search(rx, low):
            sp.kind = kind
            break
    for grade, rx in _GRADE:
        if re.search(rx, low):
            sp.grade = grade
            break
    for fin, rx in _FINISH:
        m = re.search(rx, low)
        if m and not _NEGATE.search(low[:m.start()]):
            sp.finish = fin
            break
    return sp
