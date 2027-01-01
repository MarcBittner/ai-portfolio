"""Word files with the standard library only: paragraphs in, paragraphs out."""

import io
import zipfile
from xml.etree import ElementTree
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MAX_FILE = 1_000_000
MAX_XML = 2_000_000

_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>'
)
_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Target="word/document.xml" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/></Relationships>'
)
_DOC_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Target="styles.xml" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"/></Relationships>'
)


def _style(name: str, label: str, size: int, bold: bool, before: int) -> str:
    return (
        f'<w:style w:type="paragraph" w:styleId="{name}"><w:name w:val="{label}"/>'
        f'<w:pPr><w:spacing w:before="{before}" w:after="160" w:line="276" w:lineRule="auto"/></w:pPr>'
        f'<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>{"<w:b/>" if bold else ""}'
        f'<w:sz w:val="{size}"/></w:rPr></w:style>'
    )


_STYLES = (
    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="{W}">'
    + _style("Normal", "Normal", 23, False, 0)
    + _style("Title", "Title", 34, True, 0)
    + _style("Heading1", "heading 1", 27, True, 280)
    + "</w:styles>"
)


def _clean(text: str) -> str:
    return escape("".join(c for c in text if c in "\t\n" or ord(c) >= 32))


def write(paragraphs: list[tuple[str, str]]) -> bytes:
    """paragraphs: (style, text); style is Title, Heading1 or Normal."""
    body = "".join(
        f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t xml:space="preserve">{_clean(text)}</w:t></w:r></w:p>'
        for style, text in paragraphs
    )
    document = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W}"><w:body>{body}'
        '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
        'w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>'
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in (
            ("[Content_Types].xml", _TYPES),
            ("_rels/.rels", _RELS),
            ("word/_rels/document.xml.rels", _DOC_RELS),
            ("word/styles.xml", _STYLES),
            ("word/document.xml", document),
        ):
            # A fixed date keeps the file the same from run to run.
            z.writestr(zipfile.ZipInfo(name, (2027, 1, 4, 9, 0, 0)), data, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def read(data: bytes) -> list[str]:
    """The text of each paragraph. Only the main part is opened, so macros and links are never followed."""
    if len(data) > MAX_FILE:
        raise ValueError("The Word file is too large.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_XML:
                raise ValueError("The Word file is too large.")
            xml = z.read(info)
    except (zipfile.BadZipFile, KeyError) as exc:
        raise ValueError("This is not a Word file.") from exc
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise ValueError("This Word file holds definitions that are not read.")
    root = ElementTree.fromstring(xml)
    texts = ("".join(t.text or "" for t in p.iter(f"{{{W}}}t")).strip() for p in root.iter(f"{{{W}}}p"))
    return [t for t in texts if t]
