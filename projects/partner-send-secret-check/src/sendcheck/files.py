"""Writes the made-up test files as real .docx, .xlsx, .pptx and .csv."""

import csv
import io
import struct
import zipfile
import zlib
from xml.sax.saxutils import escape, quoteattr

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PR = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "application/vnd.openxmlformats-officedocument."
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
LABEL_ID = "5d1a7c30-2f4e-4b8a-9c61-0a7e3b9d2f11"


def _rels(items):
    rows = "".join(f'<Relationship Id="rId{i}" Type="{R}/{kind}" Target="{target}"/>'
                   for i, (kind, target) in enumerate(items, 1))
    return f'{HEAD}<Relationships xmlns="{PR}">{rows}</Relationships>'


def _package(parts, types, main, label):
    root = [("officeDocument", main)]
    if label:
        root.append(("custom-properties", "docProps/custom.xml"))
        pid, props = 2, ""
        for key, value in (("Enabled", "true"), ("Name", label)):
            props += (f'<property fmtid="{{D5CDD505-2E9C-101B-9397-08002B2CF9AE}}" pid="{pid}" '
                      f'name="MSIP_Label_{LABEL_ID}_{key}"><vt:lpwstr>{escape(value)}</vt:lpwstr></property>')
            pid += 1
        parts["docProps/custom.xml"] = (
            f'{HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
            f'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">{props}</Properties>')
        types["docProps/custom.xml"] = CT + "custom-properties+xml"
    parts["_rels/.rels"] = _rels(root)
    overrides = "".join(f'<Override PartName="/{name}" ContentType="{kind}"/>' for name, kind in types.items())
    parts["[Content_Types].xml"] = (
        f'{HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
        '<Default Extension="vml" ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>'
        f"{overrides}</Types>")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(parts):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, parts[name])
    return out.getvalue()


def _png():
    """A grey page with darker stripes, standing in for a scan."""
    width, height = 210, 297
    rows = b"".join(b"\0" + bytes([120 if 30 < y < 260 and y % 12 < 4 and 25 < x < 185 else 232
                                   for x in range(width)]) for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def _run(text):
    return f'<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _scan():
    cx, cy = 5760000, 8150000
    pic = "http://schemas.openxmlformats.org/drawingml/2006/picture"
    return (f'<w:p><w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="1" name="scan"/>'
            f'<a:graphic><a:graphicData uri="{pic}"><pic:pic xmlns:pic="{pic}"><pic:nvPicPr>'
            '<pic:cNvPr id="0" name="scan.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rId2"/>'
            f'<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
            f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def _docx(items, label):
    body, comments = [], []
    for item in items:
        if "h" in item:
            body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>{_run(item["h"])}</w:p>')
        elif "p" in item:
            body.append(f"<w:p>{_run(item['p'])}</w:p>")
        elif "table" in item:
            rows = "".join("<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="2400" w:type="dxa"/></w:tcPr>'
                                              f"<w:p>{_run(c)}</w:p></w:tc>" for c in row) + "</w:tr>"
                           for row in item["table"])
            edges = "".join(f'<w:{e} w:val="single" w:sz="4"/>'
                            for e in ("top", "left", "bottom", "right", "insideH", "insideV"))
            grid = '<w:gridCol w:w="2400"/>' * len(item["table"][0])
            body.append(f"<w:tbl><w:tblPr><w:tblBorders>{edges}</w:tblBorders></w:tblPr>"
                        f"<w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl><w:p/>")
        elif "comment" in item:
            n = len(comments)
            comments.append(f'<w:comment w:id="{n}" w:author="Reviewer"><w:p>{_run(item["comment"])}</w:p></w:comment>')
            body.append(f'<w:p><w:commentRangeStart w:id="{n}"/>{_run("See comment.")}<w:commentRangeEnd w:id="{n}"/>'
                        f'<w:r><w:commentReference w:id="{n}"/></w:r></w:p>')
        elif "page_break" in item:
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        elif "scan" in item:
            body.append(_scan())
    ns = (f'xmlns:w="{W}" xmlns:r="{R}" xmlns:a="{A}" '
          'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"')
    parts = {"word/document.xml": f"{HEAD}<w:document {ns}><w:body>{''.join(body)}</w:body></w:document>",
             "word/styles.xml": (f'{HEAD}<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:styleId="Heading1">'
                                 '<w:name w:val="heading 1"/><w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>'
                                 "</w:styles>")}
    types = {"word/document.xml": CT + "wordprocessingml.document.main+xml",
             "word/styles.xml": CT + "wordprocessingml.styles+xml"}
    rels = [("styles", "styles.xml")]
    if any("scan" in i for i in items):
        rels.append(("image", "media/scan.png"))
        parts["word/media/scan.png"] = _png()
    if comments:
        rels.append(("comments", "comments.xml"))
        parts["word/comments.xml"] = f'{HEAD}<w:comments xmlns:w="{W}">{"".join(comments)}</w:comments>'
        types["word/comments.xml"] = CT + "wordprocessingml.comments+xml"
    parts["word/_rels/document.xml.rels"] = _rels(rels)
    return _package(parts, types, "word/document.xml", label)


def column(n):
    name = ""
    while n:
        n, rest = divmod(n - 1, 26)
        name = chr(65 + rest) + name
    return name


def _xlsx(sheets, label):
    parts, types, entries, rels = {}, {}, "", []
    for i, sheet in enumerate(sheets, 1):
        rows = "".join(
            f'<row r="{r}">' + "".join(f'<c r="{column(c)}{r}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
                                       for c, v in enumerate(row, 1)) + "</row>"
            for r, row in enumerate(sheet["rows"], 1))
        comment = sheet.get("comment")
        legacy = '<legacyDrawing r:id="rId2"/>' if comment else ""
        width = '<cols><col min="1" max="6" width="26" customWidth="1"/></cols>'
        parts[f"xl/worksheets/sheet{i}.xml"] = (
            f'{HEAD}<worksheet xmlns="{S}" xmlns:r="{R}">{width}<sheetData>{rows}</sheetData>{legacy}</worksheet>')
        types[f"xl/worksheets/sheet{i}.xml"] = CT + "spreadsheetml.worksheet+xml"
        state = ' state="hidden"' if sheet["hidden"] else ""
        entries += f'<sheet name={quoteattr(sheet["name"])} sheetId="{i}"{state} r:id="rId{i}"/>'
        rels.append(("worksheet", f"worksheets/sheet{i}.xml"))
        if comment:
            parts[f"xl/comments{i}.xml"] = (
                f'{HEAD}<comments xmlns="{S}"><authors><author>Reviewer</author></authors><commentList>'
                f'<comment ref="A1" authorId="0"><text><t>{escape(comment)}</t></text></comment></commentList></comments>')
            types[f"xl/comments{i}.xml"] = CT + "spreadsheetml.comments+xml"
            parts[f"xl/drawings/vmlDrawing{i}.vml"] = (
                '<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:x="urn:schemas-microsoft-com:office:excel">'
                '<v:shape id="_x0000_s1025" type="#_x0000_t202" style="visibility:hidden">'
                '<x:ClientData ObjectType="Note"><x:Row>0</x:Row><x:Column>0</x:Column></x:ClientData></v:shape></xml>')
            parts[f"xl/worksheets/_rels/sheet{i}.xml.rels"] = _rels(
                [("comments", f"../comments{i}.xml"), ("vmlDrawing", f"../drawings/vmlDrawing{i}.vml")])
    parts["xl/workbook.xml"] = f'{HEAD}<workbook xmlns="{S}" xmlns:r="{R}"><sheets>{entries}</sheets></workbook>'
    parts["xl/_rels/workbook.xml.rels"] = _rels(rels)
    types["xl/workbook.xml"] = CT + "spreadsheetml.sheet.main+xml"
    return _package(parts, types, "xl/workbook.xml", label)


NS = f'xmlns:a="{A}" xmlns:r="{R}" xmlns:p="{P}"'
TREE = ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr/>{}</p:spTree>")
CLRMAP = ('<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
          'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>')


def _theme():
    colors = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in (
        ("dk1", "000000"), ("lt1", "FFFFFF"), ("dk2", "1F2A37"), ("lt2", "EEECE1"), ("accent1", "2F6690"),
        ("accent2", "C0504D"), ("accent3", "9BBB59"), ("accent4", "8064A2"), ("accent5", "4BACC6"),
        ("accent6", "F79646"), ("hlink", "0000FF"), ("folHlink", "800080")))
    font = '<a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/>'
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    effect = "<a:effectStyle><a:effectLst/></a:effectStyle>"
    return (f'{HEAD}<a:theme xmlns:a="{A}" name="plain"><a:themeElements><a:clrScheme name="plain">{colors}'
            f'</a:clrScheme><a:fontScheme name="plain"><a:majorFont>{font}</a:majorFont><a:minorFont>{font}'
            f'</a:minorFont></a:fontScheme><a:fmtScheme name="plain"><a:fillStyleLst>{fill * 3}</a:fillStyleLst>'
            f'<a:lnStyleLst>{("<a:ln>" + fill + "</a:ln>") * 3}</a:lnStyleLst><a:effectStyleLst>{effect * 3}'
            f"</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements>"
            "</a:theme>")


def _shape(n, kind, y, height, lines, size):
    paragraphs = "".join(f'<a:p><a:r><a:rPr lang="en-US" sz="{size}"/><a:t>{escape(t)}</a:t></a:r></a:p>'
                         for t in lines) or "<a:p/>"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="s{n}"/><p:cNvSpPr/><p:nvPr><p:ph {kind}/></p:nvPr></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="600000" y="{y}"/><a:ext cx="7900000" cy="{height}"/></a:xfrm></p:spPr>'
            f"<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs}</p:txBody></p:sp>")


def _pptx(slides, label):
    parts, types, rels, ids = {}, {}, [("slideMaster", "slideMasters/slideMaster1.xml")], ""
    kind = CT + "presentationml."
    rels.append(("notesMaster", "notesMasters/notesMaster1.xml"))
    for i, slide in enumerate(slides, 1):
        shapes = _shape(2, 'type="title"', 400000, 1000000, [slide["title"]], 3200)
        shapes += _shape(3, 'idx="1"', 1700000, 4200000, slide.get("bullets", []), 2000)
        parts[f"ppt/slides/slide{i}.xml"] = f"{HEAD}<p:sld {NS}><p:cSld>{TREE.format(shapes)}</p:cSld></p:sld>"
        types[f"ppt/slides/slide{i}.xml"] = kind + "slide+xml"
        slide_rels = [("slideLayout", "../slideLayouts/slideLayout1.xml")]
        if slide.get("notes"):
            slide_rels.append(("notesSlide", f"../notesSlides/notesSlide{i}.xml"))
            notes = _shape(2, 'type="body" idx="1"', 4400000, 3000000, [slide["notes"]], 1200)
            parts[f"ppt/notesSlides/notesSlide{i}.xml"] = (
                f"{HEAD}<p:notes {NS}><p:cSld>{TREE.format(notes)}</p:cSld></p:notes>")
            parts[f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels"] = _rels(
                [("notesMaster", "../notesMasters/notesMaster1.xml"), ("slide", f"../slides/slide{i}.xml")])
            types[f"ppt/notesSlides/notesSlide{i}.xml"] = kind + "notesSlide+xml"
        parts[f"ppt/slides/_rels/slide{i}.xml.rels"] = _rels(slide_rels)
        rels.append(("slide", f"slides/slide{i}.xml"))
        ids += f'<p:sldId id="{255 + i}" r:id="rId{len(rels)}"/>'
    parts["ppt/presentation.xml"] = (
        f'{HEAD}<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst><p:sldIdLst>{ids}</p:sldIdLst>'
        '<p:sldSz cx="9144000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
    parts["ppt/_rels/presentation.xml.rels"] = _rels(rels)
    parts["ppt/slideMasters/slideMaster1.xml"] = (
        f"{HEAD}<p:sldMaster {NS}><p:cSld>{TREE.format('')}</p:cSld>{CLRMAP}<p:sldLayoutIdLst>"
        '<p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
    parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = _rels(
        [("slideLayout", "../slideLayouts/slideLayout1.xml"), ("theme", "../theme/theme1.xml")])
    parts["ppt/slideLayouts/slideLayout1.xml"] = (
        f"{HEAD}<p:sldLayout {NS}><p:cSld>{TREE.format('')}</p:cSld></p:sldLayout>")
    parts["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = _rels([("slideMaster", "../slideMasters/slideMaster1.xml")])
    parts["ppt/notesMasters/notesMaster1.xml"] = (
        f"{HEAD}<p:notesMaster {NS}><p:cSld>{TREE.format('')}</p:cSld>{CLRMAP}</p:notesMaster>")
    parts["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = _rels([("theme", "../theme/theme2.xml")])
    parts["ppt/theme/theme1.xml"] = parts["ppt/theme/theme2.xml"] = _theme()
    types.update({"ppt/presentation.xml": kind + "presentation.main+xml",
                  "ppt/slideMasters/slideMaster1.xml": kind + "slideMaster+xml",
                  "ppt/slideLayouts/slideLayout1.xml": kind + "slideLayout+xml",
                  "ppt/notesMasters/notesMaster1.xml": kind + "notesMaster+xml",
                  "ppt/theme/theme1.xml": CT + "theme+xml", "ppt/theme/theme2.xml": CT + "theme+xml"})
    return _package(parts, types, "ppt/presentation.xml", label)


def _csv(rows):
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode("utf-8")


def build(spec):
    if spec["kind"] == "csv":
        return _csv(spec["content"])
    maker = {"docx": _docx, "xlsx": _xlsx, "pptx": _pptx}[spec["kind"]]
    return maker(spec["content"], spec.get("label"))
