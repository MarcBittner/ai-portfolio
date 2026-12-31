"""Three non-API sources, one record: X12-278-style segments, a fixed-width extract, faxed form text."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass


class BadInput(ValueError):
    def __init__(self, field: str, problem: str):
        super().__init__(f"{field}: {problem}")
        self.field, self.problem = field, problem


@dataclass
class Request:
    source: str
    ref: str
    member: str
    cpt: str
    icd10: str
    urgent: bool
    note: str = ""
    confidence: float = 1.0

    @property
    def key(self) -> str:
        return f"{self.member}|{self.cpt}|{self.ref}"

    def dict(self) -> dict:
        return asdict(self) | {"key": self.key}


def checked(req: Request) -> Request:
    for field, value, pattern in (
        ("ref", req.ref, r"PA-\d{4,8}"),
        ("member", req.member, r"M\d{6}"),
        ("cpt", req.cpt, r"\d{5}"),
        ("icd10", req.icd10, r"[A-TV-Z]\d[0-9A-Z](\.?[0-9A-Z]{1,4})?"),
    ):
        if not re.fullmatch(pattern, value):
            raise BadInput(field, f"'{value[:20]}' is not in the expected form" if value else "is missing")
    return req


def parse_edi(text: str) -> list[Request]:
    out, cur = [], None
    for seg in (s.strip() for s in text.split("~")):
        if not seg:
            continue
        el = seg.split("*")
        el += [""] * (4 - len(el))
        if el[0] == "ST":
            cur = {"ref": "", "member": "", "cpt": "", "icd10": "", "urgent": False}
        elif cur is None:
            raise BadInput("ST", "a transaction must start with an ST segment")
        elif el[0] == "REF" and el[1] == "BB":
            cur["ref"] = el[2]
        elif el[0] == "NM1" and el[1] == "IL":
            cur["member"] = el[2]
        elif el[0] == "UM":
            cur["urgent"] = el[1] == "U"
        elif el[0] == "SV1":
            cur["cpt"] = el[1].split(":")[-1]
        elif el[0] == "HI":
            cur["icd10"] = el[1].split(":")[-1]
        elif el[0] == "SE":
            out.append(checked(Request("edi", **cur)))
            cur = None
    if cur is not None:
        raise BadInput("SE", "the last transaction is not closed")
    if not out:
        raise BadInput("file", "no transaction found")
    return out


def parse_fixed(text: str) -> list[Request]:
    """Columns: D, ref(10), member(7), cpt(5), icd10(8), urgency(1). Trailer: T and the record count."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines or not re.fullmatch(r"T\d{4}", lines[-1].strip()):
        raise BadInput("trailer", "the file has no trailer line")
    body, expected = lines[:-1], int(lines[-1].strip()[1:])
    if len(body) != expected:
        raise BadInput("trailer", f"says {expected} records, the file has {len(body)}; nothing was queued")
    out = []
    for ln in body:
        ln = ln.ljust(32)
        if ln[0] != "D":
            raise BadInput("record type", f"'{ln[0]}' is not D")
        out.append(checked(Request("mainframe", ln[1:11].strip(), ln[11:18].strip(), ln[18:23].strip(), ln[23:31].strip(), ln[31] == "U")))
    return out


LABELS = {"ref": r"(?:Request|Ref)\s*#?", "member": r"Member\s*ID", "cpt": r"(?:CPT|Procedure code)", "icd10": r"(?:ICD-?10|Diagnosis)", "urgent": r"Priority", "note": r"Clinical note"}


def parse_fax(text: str) -> list[Request]:
    """Reads labelled lines. A field found only by its shape (no label) lowers the confidence."""
    found, confidence = {}, 1.0
    for field, label in LABELS.items():
        m = re.search(rf"^\s*{label}\s*[:\-]\s*(.+)$", text, re.I | re.M)
        found[field] = m.group(1).strip() if m else ""
    shapes = {"ref": r"\bPA-\d{4,8}\b", "member": r"\bM\d{6}\b", "cpt": r"(?<![-\w])\d{5}\b", "icd10": r"\b[A-TV-Z]\d\d\.[0-9A-Z]{1,4}\b"}
    for field, shape in shapes.items():
        if not found[field]:
            m = re.search(shape, text)
            found[field] = m.group(0) if m else ""
            confidence -= 0.15
    note = redact(found["note"] or text)
    req = Request("fax", found["ref"], found["member"], found["cpt"], found["icd10"], found["urgent"].lower().startswith(("urgent", "expedited")), note[:400], round(confidence, 2))
    return [checked(req)]


def redact(text: str) -> str:
    text = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[SSN]", text)
    text = re.sub(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b", "[PHONE]", text)
    text = re.sub(r"\b\d{1,2}/\d{1,2}/\d{4}\b", "[DATE]", text)
    text = re.sub(r"\bM\d{6}\b", "[MEMBER]", text)
    return re.sub(r"(?im)^(\s*(?:patient|name)\s*:\s*).+$", r"\1[NAME]", text)


PARSERS = {"edi": parse_edi, "mainframe": parse_fixed, "fax": parse_fax}
