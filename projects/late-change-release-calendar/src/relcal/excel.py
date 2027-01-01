"""The same figures as the page, as one .xlsx file written with the standard library."""

import re
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
EPOCH = date(1899, 12, 30)
# cell formats in STYLES: 0 text, 1 heading, 2 date
STYLES = (
    f'<styleSheet xmlns="{MAIN}"><numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd"/></numFmts>'
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/>'
    '</font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill '
    'patternType="gray125"/></fill></fills><borders count="1"><border/></borders>'
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="3">'
    '<xf xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
    '<xf xfId="0" fontId="1" applyFont="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
    '<xf xfId="0" numFmtId="164" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"/></xf>'
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


def _cell(ref, value, style=0):
    if isinstance(value, date):
        return f'<c r="{ref}" s="2"><v>{(value - EPOCH).days}</v></c>'
    text = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value)))
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def _sheet(heads, widths, lines):
    rows = "".join(
        f'<row r="{n}">' + "".join(_cell(f"{chr(65 + i)}{n}", v, 1 if n == 1 else 0) for i, v in enumerate(line))
        + "</row>" for n, line in enumerate([heads, *lines], 1))
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
    return (f'<worksheet xmlns="{MAIN}"><sheetViews><sheetView workbookViewId="0">'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{cols}</cols><sheetData>{rows}</sheetData></worksheet>')


def _package(sheets):
    numbered = list(enumerate(sheets, 1))
    parts = {
        "[Content_Types].xml":
            f'<Types xmlns="{PACKAGE}/content-types"><Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" '
            f'ContentType="{TYPE}.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="{TYPE}.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="{TYPE}.worksheet+xml"/>'
                      for n, _ in numbered) + "</Types>",
        "_rels/.rels":
            f'<Relationships xmlns="{PACKAGE}/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" '
            'Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml":
            f'<workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>'
            + "".join(f'<sheet name={quoteattr(name)} sheetId="{n}" r:id="rId{n}"/>' for n, (name, *_) in numbered)
            + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels":
            f'<Relationships xmlns="{PACKAGE}/relationships">'
            + "".join(f'<Relationship Id="rId{n}" Type="{REL}/worksheet" Target="worksheets/sheet{n}.xml"/>'
                      for n, _ in numbered)
            + f'<Relationship Id="rId{len(sheets) + 1}" Type="{REL}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": STYLES,
    }
    parts.update({f"xl/worksheets/sheet{n}.xml": _sheet(*body) for n, (_, *body) in numbered})
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for path, xml in parts.items():
            archive.writestr(path, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + xml)
    return out.getvalue()


def _decisions(data):
    today = date.fromisoformat(data["today"])
    for row in data["rows"]:
        if row["state"] == "no-go":
            failed = next(c for c in row["checks"] if c["state"] == "fails")
            yield [f"{row['name']}: {failed['label']}. {failed['note']} {row['if_not']}", row["owner"],
                   date.fromisoformat(row["decide_by_date"])]
        if row["missed_days"]:
            text = (f"{row['name']}: the contract date {row['contract_text']} is missed by {row['missed_days']} "
                    "days. Take it up with the client.")
            yield [text, "Release manager", today]
        if row["moved"]:
            yield [f"{row['name']}: send the new date to {row['client']}.", "Release manager", today]


def workbook(data):
    return _package([
        ("Calendar", ["Release", "Client", "Old date", "New date", "Test days", "Go or no-go", "Why", "Sample data"],
         [22, 10, 12, 12, 18, 14, 80, 24],
         [[r["name"], r["client"], date.fromisoformat(r["old"]), date.fromisoformat(r["new"]), r["test_text"],
           r["state"], r["reason"], "Made up"] for r in data["rows"]]),
        ("Decisions", ["Decision", "Owner", "By"], [90, 24, 12], list(_decisions(data))),
        ("Messages", ["Release", "Message (not sent)"], [22, 100],
         [[r["name"], r["message"]] for r in data["rows"] if r["message"]]),
    ])
