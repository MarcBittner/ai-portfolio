"""Reads .docx, .xlsx, .pptx and .csv into blocks of text that know where they stand."""

import csv
import io
import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

from .files import A, P, R, S, W

EMU_SCAN = 5_400_000  # a picture taller than 15 cm is taken for a scanned page
UNIT_IN_HEADER = re.compile(r"^(.*?)\s*\(([^()]{1,8})\)$")
NUMBER = re.compile(r"^\d+(?:[.,]\d+)?$")


@dataclass
class Block:
    text: str
    where: str
    plain: str = ""  # the same block read as running text, without the column headers
    table: bool = False

    def __post_init__(self):
        self.plain = self.plain or self.text


@dataclass
class Doc:
    blocks: list = field(default_factory=list)
    label: str | None = None
    unread: list = field(default_factory=list)


def _xml(z, name):
    return ET.fromstring(z.read(name))


def _text(node, ns):
    return "".join(t.text or "" for t in node.iter(f"{{{ns}}}t"))


def _targets(z, part):
    """rId -> part name, for the relationships of one part."""
    folder, name = posixpath.split(part)
    rels = posixpath.join(folder, "_rels", name + ".rels")
    if rels not in z.namelist():
        return {}
    return {r.get("Id"): (r.get("Type").rsplit("/", 1)[1], posixpath.normpath(posixpath.join(folder, r.get("Target"))))
            for r in _xml(z, rels)}


def _label(z):
    if "docProps/custom.xml" in z.namelist():
        for prop in _xml(z, "docProps/custom.xml"):
            name = prop.get("name", "")
            if name.startswith("MSIP_Label_") and name.endswith("_Name"):
                return "".join(prop.itertext()).strip()
    return None


def table_blocks(rows, caption, where):
    """One block per row, each value with its column header, so that a header far above still counts.

    rows: (number, [cell texts]). The first row with two or more cells is the header; rows above it are title rows.
    """
    blocks, header = [], None
    for number, cells in rows:
        plain = " ".join(c for c in cells if c)
        if not plain:
            continue
        if header is None:
            if len([c for c in cells if c]) > 1:
                header = cells
            blocks.append(Block(f"{caption}: {plain}" if caption else plain, where(number), plain, True))
            continue
        pairs = []
        for i, value in enumerate(cells):
            if not value:
                continue
            name = header[i] if i < len(header) else ""
            unit = UNIT_IN_HEADER.match(name)
            if unit and NUMBER.match(value):
                name, value = unit.group(1), f"{value} {unit.group(2)}"
            pairs.append(f"{name}: {value}" if name else value)
        text = " | ".join(pairs)
        blocks.append(Block(f"{caption} | {text}" if caption else text, where(number), plain, True))
    return blocks


def _docx(z, doc):
    body = _xml(z, "word/document.xml").find(f"{{{W}}}body")
    paged = any(b.get(f"{{{W}}}type") == "page" for b in body.iter(f"{{{W}}}br"))
    page, comment_page = 1, {}
    for node in body:
        here = f"page {page}" if paged else "text"
        for ref in node.iter(f"{{{W}}}commentReference"):
            comment_page[ref.get(f"{{{W}}}id")] = here
        if node.tag == f"{{{W}}}tbl":
            rows = [(n, [_text(c, W) for c in tr.findall(f"{{{W}}}tc")])
                    for n, tr in enumerate(node.findall(f"{{{W}}}tr"), 1)]
            doc.blocks += table_blocks(rows, "", lambda n, at=here: f"table on {at}, row {n}")
            continue
        text = _text(node, W)
        if text:
            doc.blocks.append(Block(text, here))
        tall = any(int(e.get("cy", "0")) > EMU_SCAN for e in node.iter() if e.tag.endswith("}extent"))
        if tall and not text:
            doc.unread.append(here if paged else "one page")
        page += sum(1 for b in node.iter(f"{{{W}}}br") if b.get(f"{{{W}}}type") == "page")
    for name in sorted(z.namelist()):
        if re.match(r"word/(header|footer|footnotes|endnotes)\d*\.xml$", name):
            doc.blocks += [Block(t, "header or footer") for t in [_text(_xml(z, name), W)] if t]
    if "word/comments.xml" in z.namelist():
        for c in _xml(z, "word/comments.xml"):
            at = comment_page.get(c.get(f"{{{W}}}id"), "text")
            doc.blocks.append(Block(_text(c, W), f"comment on {at}"))


def _xlsx(z, doc):
    book = _xml(z, "xl/workbook.xml")
    targets = _targets(z, "xl/workbook.xml")
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = [_text(si, S) for si in _xml(z, "xl/sharedStrings.xml")]
    for sheet in book.find(f"{{{S}}}sheets"):
        part = targets[sheet.get(f"{{{R}}}id")][1]
        name = sheet.get("name")
        hidden = " (hidden sheet)" if sheet.get("state") in ("hidden", "veryHidden") else ""
        rows = []
        for row in _xml(z, part).iter(f"{{{S}}}row"):
            cells = {}
            for c in row.findall(f"{{{S}}}c"):
                if c.get("t") == "inlineStr":
                    value = _text(c, S)
                else:
                    v = c.find(f"{{{S}}}v")
                    value = "" if v is None else v.text or ""
                    if c.get("t") == "s":
                        value = shared[int(value)]
                letters = re.match(r"[A-Z]+", c.get("r")).group()
                index = 0
                for ch in letters:
                    index = index * 26 + ord(ch) - 64
                cells[index] = value
            if cells:
                rows.append((int(row.get("r")), [cells.get(i, "") for i in range(1, max(cells) + 1)]))
        doc.blocks += table_blocks(rows, name, lambda n, s=name, h=hidden: f"sheet '{s}', row {n}{h}")
        for kind, target in _targets(z, part).values():
            if kind == "comments":
                for c in _xml(z, target).iter(f"{{{S}}}comment"):
                    doc.blocks.append(Block(_text(c, S), f"comment in sheet '{name}', cell {c.get('ref')}{hidden}"))


def _pptx(z, doc):
    pres = _xml(z, "ppt/presentation.xml")
    targets = _targets(z, "ppt/presentation.xml")
    for number, slide in enumerate(pres.find(f"{{{P}}}sldIdLst"), 1):
        part = targets[slide.get(f"{{{R}}}id")][1]
        root = _xml(z, part)
        lines = [_text(p, A) for p in root.iter(f"{{{A}}}p")]
        doc.blocks += [Block(t, f"slide {number}") for t in lines if t]
        if not any(lines) and next(root.iter(f"{{{P}}}pic"), None) is not None:
            doc.unread.append(f"slide {number}")
        for kind, target in _targets(z, part).values():
            if kind in ("notesSlide", "comments"):
                what = "notes of" if kind == "notesSlide" else "comment on"
                lines = [_text(p, A) for p in _xml(z, target).iter(f"{{{A}}}p")]
                doc.blocks += [Block(t, f"{what} slide {number}") for t in lines if t]


def read(filename, data):
    doc = Doc()
    kind = filename.rsplit(".", 1)[-1].lower()
    if kind == "csv":
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        if rows:
            doc.blocks.append(Block(" | ".join(rows[0]), "line 1, the column names"))
            doc.blocks += [Block(" | ".join(f"{h}: {v}" for h, v in zip(rows[0], row)), f"line {n}",
                                 " ".join(row), True) for n, row in enumerate(rows[1:], 2)]
    else:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            doc.label = _label(z)
            {"docx": _docx, "xlsx": _xlsx, "pptx": _pptx}[kind](z, doc)
    if not doc.blocks and not doc.unread:
        doc.unread.append("the whole file")
    return doc
