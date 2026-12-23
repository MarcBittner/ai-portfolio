import io
from dataclasses import dataclass

import pdfplumber
import pypdfium2 as pdfium

from . import qa, roles, tables
from .layout import read_lines

PIPELINES = {"flat": "Plain text", "rules": "Layout + rules", "model": "Layout + PyTorch"}


@dataclass
class Index:
    text: list[str]
    parsed: dict[str, tables.Parsed]


def index(pdf: bytes, net) -> Index:
    lines = read_lines(pdf)
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        text = [p.extract_text() or "" for p in doc.pages]
    return Index(text, {
        "rules": tables.build(lines, [roles.rule_role(x) for x in lines]),
        "model": tables.build(lines, roles.model_roles(net, lines)),
    })


def ask(idx: Index, question: str, pipeline: str) -> qa.Answer:
    if pipeline == "flat":
        return qa.flat_answer(question, idx.text)
    return qa.answer(question, idx.parsed[pipeline])


def page_png(pdf: bytes, number: int, scale: float = 1.5) -> bytes:
    doc = pdfium.PdfDocument(pdf)
    try:
        page = doc[number - 1]
        if max(page.get_size()) > 1500:
            raise ValueError("page too large to draw")
        buf = io.BytesIO()
        page.render(scale=scale).to_pil().convert("L").save(buf, "PNG", optimize=True)
        return buf.getvalue()
    finally:
        doc.close()
