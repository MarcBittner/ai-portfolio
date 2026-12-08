"""Order lines from free text or sheet rows. Deterministic; the model only handles ambiguity."""

import re

from .data import CASE_SIZE

LINE = re.compile(
    r"^\D*?(\d+)\s+(?:(x)\s+|(cases?|cs)\s+(?:of\s+)?|(?:units?|pcs)\s+(?:of\s+)?)?(.+)$", re.I
)


def _line(seg: str) -> dict | None:
    seg = re.split(r"\.\s", seg.strip() + " ")[0].strip(" .;")
    m = LINE.match(seg)
    if not m:
        return None
    qty = int(m.group(1)) * (CASE_SIZE if m.group(3) else 1)
    rest = m.group(4).strip()
    ctx = " ".join(re.findall(r"\(([^)]*)\)", rest))
    query = re.sub(r"\([^)]*\)", "", rest).strip(" ,")
    return {"raw": seg, "qty": qty, "query": query, "context": ctx} if query else None


def from_text(body: str) -> list[dict]:
    out = []
    for row in body.splitlines():
        for seg in re.split(r"\s+and\s+(?=\d)", row):
            ln = _line(seg)
            if ln:
                out.append(ln)
    return out


def from_rows(rows: list[list[str]]) -> list[dict]:
    out = []
    for r in rows:
        if len(r) >= 2 and r[1].strip().isdigit():
            out.append(
                {"raw": ", ".join(r), "qty": int(r[1]), "query": r[0].strip(), "context": ""}
            )
    return out
