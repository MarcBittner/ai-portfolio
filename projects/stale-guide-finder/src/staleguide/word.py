"""Word files in and out, with the standard library only.

Out: a guide with every change as a tracked change, so a reviewer can accept or reject it.
In: headings, lists, bold text and tables of an existing guide, as plain marked-up text.
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape

from .facts import UnreadableFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
AUTHOR = "stale-guide-finder"
MAX_XML = 12_000_000

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\
<Default Extension="xml" ContentType="application/xml"/>\
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-\
officedocument.wordprocessingml.document.main+xml"/>\
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-\
officedocument.wordprocessingml.styles+xml"/>\
<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-\
officedocument.wordprocessingml.numbering+xml"/>\
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.\
core-properties+xml"/></Types>"""
REL = "http://schemas.openxmlformats.org"
RELS = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{REL}/package/2006/relationships"><Relationship Id="rId1" \
Type="{REL}/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>\
<Relationship Id="rId2" Type="{REL}/package/2006/relationships/metadata/core-properties" \
Target="docProps/core.xml"/></Relationships>"""
DOC_RELS = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{REL}/package/2006/relationships"><Relationship Id="rId1" \
Type="{REL}/officeDocument/2006/relationships/styles" Target="styles.xml"/>\
<Relationship Id="rId2" Type="{REL}/officeDocument/2006/relationships/numbering" \
Target="numbering.xml"/></Relationships>"""


def _styles() -> str:
    heads = "".join(
        f'<w:style w:type="paragraph" w:styleId="Heading{n}"><w:name w:val="heading {n}"/>'
        '<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        f'<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="80"/>'
        f'<w:outlineLvl w:val="{n - 1}"/></w:pPr>'
        f'<w:rPr><w:b/><w:sz w:val="{size}"/></w:rPr></w:style>'
        for n, size in ((1, 36), (2, 28), (3, 24)))
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {NS}>'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            '<w:sz w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name '
            'w:val="Normal"/><w:pPr><w:spacing w:after="120"/></w:pPr></w:style>'
            f"{heads}</w:styles>")


def _numbering(lists: int) -> str:
    def abstract(n: int, fmt: str, text: str) -> str:
        return (f'<w:abstractNum w:abstractNumId="{n}"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                f'<w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/><w:pPr><w:ind '
                'w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>')
    nums = "".join(
        f'<w:num w:numId="{n + 2}"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="0">'
        '<w:startOverride w:val="1"/></w:lvlOverride></w:num>' for n in range(lists))
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {NS}>'
            + abstract(0, "bullet", "\u2022") + abstract(1, "decimal", "%1.")
            + '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>' + nums
            + "</w:numbering>")


def _clean(text: str) -> str:
    return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", text))


def write_docx(title: str, lines: list[tuple], stamp: str) -> bytes:
    """`lines` is the output of report.redline: (state, text, [(state, words)])."""
    body, ids, lists, in_list = [], iter(range(1, 1_000_000)), 0, False

    def mark() -> str:
        return f'w:id="{next(ids)}" w:author="{AUTHOR}" w:date="{stamp}T09:00:00Z"'

    for state, text, runs in lines:
        if not text.strip():
            in_list = False
            continue
        m = re.match(r"^\s*(#{1,6}\s+|\d+[.)]\s+|[-*•]\s+)?", text)
        marker = (m.group(1) or "").strip()
        props = ""
        if marker.startswith("#"):
            props, in_list = f'<w:pStyle w:val="Heading{min(len(marker), 3)}"/>', False
        elif marker[:1].isdigit():
            if not in_list:
                lists, in_list = lists + 1, True
            props = f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{lists + 1}"/></w:numPr>'
        elif marker:
            props = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
        if state != "equal":
            props += f"<w:rPr><w:{state} {mark()}/></w:rPr>"
        out, skip = [], m.end()
        bold = {"old": False, "new": False}
        for kind, words in runs:
            cut = min(skip, len(words)) if kind != "del" or state == "del" else 0
            skip, words = skip - cut, words[cut:]
            for i, piece in enumerate(words.split("**")):
                if i:
                    for side in {"equal": ("old", "new"), "del": ("old",), "ins": ("new",)}[kind]:
                        bold[side] = not bold[side]
                if not piece:
                    continue
                tag = "delText" if kind == "del" else "t"
                look = "<w:rPr><w:b/></w:rPr>" if bold["old" if kind == "del" else "new"] else ""
                run = (f'<w:r>{look}<w:{tag} xml:space="preserve">{_clean(piece)}'
                       f"</w:{tag}></w:r>")
                out.append(run if kind == "equal" else f"<w:{kind} {mark()}>{run}</w:{kind}>")
        body.append(f"<w:p><w:pPr>{props}</w:pPr>{''.join(out)}</w:p>")
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>'
                f"{''.join(body)}<w:sectPr/></w:body></w:document>")
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            f'xmlns:cp="{REL}/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{_clean(title)}</dc:title><dc:language>en-US</dc:language>"
            "</cp:coreProperties>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", RELS),
                              ("word/_rels/document.xml.rels", DOC_RELS),
                              ("word/document.xml", document), ("word/styles.xml", _styles()),
                              ("word/numbering.xml", _numbering(lists)),
                              ("docProps/core.xml", core)):
            z.writestr(name, content)
    return buffer.getvalue()


def _part(z: zipfile.ZipFile, name: str) -> ET.Element | None:
    try:
        with z.open(name) as f:
            data = f.read(MAX_XML + 1)
    except KeyError:
        return None
    if len(data) > MAX_XML:
        raise UnreadableFile("The Word file unpacks to more than 12 MB of text.")
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise UnreadableFile("The Word file contains a document type declaration.")
    return ET.fromstring(data)


def _val(el: ET.Element | None, default: str = "") -> str:
    return default if el is None else el.get(f"{W}val", default)


def _on(el: ET.Element | None) -> bool:
    return el is not None and _val(el, "1") not in ("0", "false", "off")


def _inline(p: ET.Element) -> str:
    """Text of a paragraph with bold kept as **bold**. Deleted text is left out."""
    parts: list[list] = []

    def walk(el: ET.Element) -> None:
        for child in el:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "r":
                look = child.find(f"{W}rPr")
                bold = look is not None and (
                    _on(look.find(f"{W}b")) or _val(look.find(f"{W}rStyle")) == "Strong")
                text = "".join(
                    t.text or "" if t.tag == f"{W}t" else " "
                    for t in child if t.tag in (f"{W}t", f"{W}tab", f"{W}br"))
                if parts and parts[-1][0] == bold:
                    parts[-1][1] += text
                elif text:
                    parts.append([bold, text])
            elif tag not in ("del", "moveFrom", "Fallback", "pPr"):
                walk(child)

    walk(p)
    out = ""
    for bold, text in parts:
        core = text.strip()
        out += text.replace(core, f"**{core}**", 1) if bold and core else text
    return re.sub(r"\s+", " ", out).strip()


def read_docx(name: str, data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            root, styles, numbers = (_part(z, f"word/{n}.xml")
                                     for n in ("document", "styles", "numbering"))
    except (zipfile.BadZipFile, ET.ParseError, RuntimeError, NotImplementedError, EOFError,
            OSError) as e:
        raise UnreadableFile(f"{name}: not a readable Word file.") from e
    if root is None:
        raise UnreadableFile(f"{name}: not a Word document (.docx).")
    headings, style_num = {}, {}
    for style in styles.iter(f"{W}style") if styles is not None else ():
        sid = style.get(f"{W}styleId", "")
        m = re.fullmatch(r"heading (\d)", _val(style.find(f"{W}name")).lower())
        if m or _val(style.find(f"{W}name")).lower() == "title":
            headings[sid] = int(m.group(1)) if m else 1
        num = style.find(f"{W}pPr/{W}numPr/{W}numId")
        if num is not None:
            style_num[sid] = _val(num)
    formats: dict[str, str] = {}
    if numbers is not None:
        first = {a.get(f"{W}abstractNumId"): _val(a.find(f"{W}lvl/{W}numFmt"))
                 for a in numbers.iter(f"{W}abstractNum")}
        formats = {n.get(f"{W}numId"): first.get(_val(n.find(f"{W}abstractNumId")), "")
                   for n in numbers.iter(f"{W}num")}
    lines: list[str] = []
    counters: dict[str, int] = {}
    last_list = ""

    def paragraph(p: ET.Element) -> None:
        nonlocal last_list
        text = _inline(p)
        if not text:
            return
        style = _val(p.find(f"{W}pPr/{W}pStyle"))
        num = _val(p.find(f"{W}pPr/{W}numPr/{W}numId")) or style_num.get(style, "")
        if style in headings:
            lines.extend(["", "#" * min(headings[style], 6) + " " + text.replace("**", ""), ""])
            last_list = ""
        elif num and num != "0":
            if last_list != num:
                lines.append("")
            last_list = num
            if formats.get(num) == "bullet":
                lines.append(f"- {text}")
            else:
                counters[num] = counters.get(num, 0) + 1
                lines.append(f"{counters[num]}. {text}")
        else:
            if last_list:
                lines.append("")
            last_list = ""
            lines.append(text)

    def walk(el: ET.Element) -> None:
        for child in el:
            if child.tag == f"{W}p":
                paragraph(child)
            elif child.tag == f"{W}tbl":
                for row in child.iter(f"{W}tr"):
                    cells = [" ".join(filter(None, map(_inline, c.iter(f"{W}p"))))
                             for c in row.iter(f"{W}tc")]
                    if any(cells):
                        lines.append(" | ".join(cells))
            elif not child.tag.endswith(("}del", "}moveFrom")):
                walk(child)

    walk(root)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"
