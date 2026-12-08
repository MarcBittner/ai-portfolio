"""Ingestion: OCR repair for scans, PII redaction, structure-aware units with page/char spans.

Spans index the page text AFTER repair and redaction, so a citation always points at text
that exists in the index and that no one can read PII from.
"""
import hashlib
import re
from dataclasses import dataclass

from regreview.corpus import DOCS, Doc

PII = (
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("PHONE", re.compile(r"\b\d{3}-\d{3}-\d{4}\b")),
)
_OCR_ZERO = re.compile(r"(?<=\d)[Oo](?!\w)|(?<=\d)[Oo](?=\d)|\b[Oo](?=\d)")
_HEADING = re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?[A-Z][A-Z0-9 ,&/-]{3,}$")
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


@dataclass(frozen=True)
class Unit:
    id: int
    doc_id: str
    page: int
    start: int
    end: int
    text: str
    kind: str
    section: str
    index_text: str


@dataclass
class PageInfo:
    doc_id: str
    page: int
    text: str
    sha: str
    ocr_repairs: int
    redactions: dict


def repair_ocr(text: str) -> tuple[str, int]:
    return _OCR_ZERO.subn("0", text)


def redact(text: str) -> tuple[str, dict]:
    counts: dict[str, int] = {}
    for label, rx in PII:
        text, n = rx.subn(f"[{label}]", text)
        if n:
            counts[label] = n
    return text, counts


def _units_for_page(doc: Doc, page: int, text: str, first_id: int) -> list[Unit]:
    units: list[Unit] = []
    section, header_cells = "", None
    pos = 0
    for line in text.split("\n"):
        start = pos
        pos += len(line) + 1
        if not line.strip():
            continue
        if _HEADING.match(line.strip()):
            section, header_cells = line.strip(), None
            continue
        cells = [c.strip() for c in line.split(" | ")]
        if len(cells) > 1:
            if header_cells is None and not any(ch.isdigit() or ch == ":" for ch in line):
                header_cells = cells
                continue
            labelled = (
                "; ".join(f"{h}: {c}" for h, c in zip(header_cells, cells, strict=False))
                if header_cells else line
            )
            units.append(Unit(first_id + len(units), doc.id, page, start, start + len(line),
                              line, "row", section, f"{doc.title}. {section}. {labelled}"))
            continue
        header_cells = None
        offset = 0
        for sent in _SENT.split(line):
            s = line.index(sent, offset)
            offset = s + len(sent)
            units.append(Unit(first_id + len(units), doc.id, page, start + s, start + s + len(sent),
                              sent, "sentence", section, f"{doc.title}. {section}. {sent}"))
    return units


@dataclass
class Corpus:
    units: list[Unit]
    pages: dict[tuple[str, int], PageInfo]
    docs: tuple[Doc, ...]

    def page_text(self, doc_id: str, page: int) -> str:
        return self.pages[(doc_id, page)].text


def build_corpus(docs: tuple[Doc, ...] = DOCS) -> Corpus:
    units: list[Unit] = []
    pages: dict[tuple[str, int], PageInfo] = {}
    for doc in docs:
        for n, raw in enumerate(doc.pages, start=1):
            text, repairs = repair_ocr(raw) if doc.scan else (raw, 0)
            text, red = redact(text)
            pages[(doc.id, n)] = PageInfo(doc.id, n, text, hashlib.sha256(text.encode()).hexdigest()[:12],
                                          repairs, red)
            units += _units_for_page(doc, n, text, len(units))
    return Corpus(units, pages, docs)
