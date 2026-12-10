from dataclasses import dataclass, field

from .corpus import DOCS, SECTIONS

WINDOW = 260


@dataclass
class Chunk:
    id: str
    doc: str
    page: int
    title: str
    text: str
    sec: str = ""
    kind: str = "text"
    warnings: list[str] = field(default_factory=list)
    key: str = ""

    @property
    def cite(self) -> str:
        where = f"{DOCS[self.doc]}, p.{self.page}"
        return f"{where}, section {self.sec} {self.title}" if self.sec else where


def layout_chunks() -> list[Chunk]:
    """One chunk per procedure or text section (steps and warnings stay together), one per table row with its caption."""
    out = []
    for s in SECTIONS:
        base = f"{s['doc']}-{s['sec']}"
        if s["kind"] == "table":
            for row in s["rows"]:
                cells = "; ".join(f"{h}: {c}" for h, c in zip(s["header"], row, strict=True))
                out.append(Chunk(f"{base}/{row[0]}", s["doc"], s["page"], s["title"], f"{s['caption']}. {cells}", s["sec"], "table", key=row[0]))
        else:
            warns = [ln for ln in s["lines"] if ln.startswith(("WARNING:", "CAUTION:"))]
            out.append(Chunk(base, s["doc"], s["page"], s["title"], f"{s['title']}\n" + "\n".join(s["lines"]), s["sec"], s["kind"], warns))
    return out


def naive_chunks(window: int = WINDOW) -> list[Chunk]:
    """Fixed windows over each document's flattened text: ignores steps, warnings and table rows."""
    out = []
    for doc in DOCS:
        parts, pages = [], []
        for s in (x for x in SECTIONS if x["doc"] == doc):
            if s["kind"] == "table":
                body = " ".join(" ".join(r) for r in s["rows"])
                text = f"{s['title']} {s['caption']} {' '.join(s['header'])} {body}"
            else:
                text = f"{s['title']} " + " ".join(s["lines"])
            parts.append(text)
            pages.append((sum(len(p) + 1 for p in parts[:-1]), s["page"]))
        flat = " ".join(parts)
        for i in range(0, len(flat), window):
            page = max(p for start, p in pages if start <= i)
            out.append(Chunk(f"{doc}-w{i // window}", doc, page, "", flat[i : i + window]))
    return out


def build(mode: str) -> list[Chunk]:
    if mode == "layout":
        return layout_chunks()
    if mode == "naive":
        return naive_chunks()
    raise ValueError(mode)
