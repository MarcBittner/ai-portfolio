"""Writes src/sheetrules/sample.xlsx: a year of quotes from an invented metal parts maker. Run: python tools/make_sample.py

The habits below are what the people in the example do. The app never reads this file; it only gets the workbook.
"""
import random
import zipfile
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

MARKUP = {"Brackets": 0.35, "Housings": 0.42, "Pressure vessels": 0.3, "Shafts": 0.38, "Weldments": 0.33}
CUSTOMERS = ["Alder Foods", "Harbor Cranes", "Mesa Pumps", "Northline Rail", "Summit Packaging", "Tri-Valley Water"]
HEAD = ["Quote", "Date", "Customer", "Product line", "Ship to", "Rush", "Qty", "Unit cost", "Cost", "Markup", "Price",
        "Margin", "Approver", "Entered by", "Comment"]


def rows():
    rng = random.Random(8)
    day, out, slow, n = date(2026, 1, 5), [], 0, 0
    while len(out) < 184:
        n += 1
        day += timedelta(days=rng.choice([0, 1, 1, 2, 3]))
        customer = rng.choice(CUSTOMERS)
        line = rng.choices(list(MARKUP), [30, 25, 9, 22, 14])[0]
        ship = rng.choices(["Domestic", "Canada", "Mexico"], [76, 12, 12])[0]
        rush = "Yes" if rng.random() < 0.13 and ship != "Mexico" else "No"
        if customer == "Harbor Cranes":
            ship = "Domestic"
        qty = rng.choice([5, 10, 20, 25, 40, 50, 80, 100, 150])
        unit = round(rng.uniform(18, 420), 2)
        cost = round(qty * unit, 2)
        formula = int(cost * (1 + MARKUP[line]) + 0.5)
        price, comment = formula, ""
        if customer == "Harbor Cranes":
            price, comment = formula * 0.94, "frame contract" if rng.random() < 0.3 else ""
        elif rush == "Yes":
            slow += 1
            if slow in (4, 11):
                comment = "rush, but no charge, we were late last time"
            else:
                price, comment = formula * 1.15, "rush" if rng.random() < 0.3 else ""
        elif ship == "Mexico":
            price, comment = formula * 1.08, "crate + customs papers" if rng.random() < 0.3 else ""
        price = formula if price == formula else int(price / 5 + 0.5) * 5
        if 48_800 < price < 51_400 or formula < 900:
            continue
        margin = round(1 - cost / price, 3)
        approver = "Sales manager" if margin < 0.24 else "None"
        if line == "Pressure vessels":
            approver = "Quality lead"
        if price >= 50_000:
            approver = "Plant director"
        out.append([f"Q-{1000 + n}", day, customer, line, ship, rush, qty, unit, cost, MARKUP[line], price, margin,
                    approver, rng.choice(["Dana", "Luis", "Priya"]), comment])
    plain = [r for r in out if r[4] == "Domestic" and r[5] == "No" and r[2] != "Harbor Cranes"
             and r[3] in ("Brackets", "Housings", "Shafts") and 8_000 < r[10] < 30_000]
    slip, match, once = plain[7], plain[15], plain[24]
    slip[10] = slip[10] // 10
    match[10], match[14] = int(match[10] * 0.95 / 5) * 5, "matched another offer"
    once[12], once[14] = "Sales manager", "new customer, wanted a second look"
    for r in (slip, match):
        r[11] = round(1 - r[8] / r[10], 3)
        r[12] = "Sales manager" if r[11] < 0.24 else "None"
    return out


def cell(at, value, formula=None, style=0):
    s = f' s="{style}"' if style else ""
    f = f"<f>{escape(formula)}</f>" if formula else ""
    if isinstance(value, str):
        kind = "str" if formula else "inlineStr"
        body = f"<v>{escape(value)}</v>" if formula else f"<is><t>{escape(value)}</t></is>"
        return f'<c r="{at}"{s} t="{kind}">{f}{body}</c>'
    return f'<c r="{at}"{s}>{f}<v>{value!r}</v></c>'


def sheet_xml(lines, widths=""):
    body = "".join(f'<row r="{i}">{"".join(cells)}</row>' for i, cells in lines)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/'
            f'spreadsheetml/2006/main">{widths}<sheetData>{body}</sheetData></worksheet>')


def quotes():
    lines = [(1, [cell(f"{chr(65 + i)}1", h, style=1) for i, h in enumerate(HEAD)])]
    for i, r in enumerate(rows(), 2):
        formulas = {"I": f"ROUND(G{i}*H{i},2)", "J": f"VLOOKUP(D{i},Lists!$A$2:$B$6,2,FALSE)", "K": f"ROUND(I{i}*(1+J{i}),0)",
                    "L": f"ROUND(1-I{i}/K{i},3)", "M": f'IF(L{i}<Lists!$E$2,"Sales manager","None")'}
        formula_price = int(r[8] * (1 + r[9]) + 0.5)
        if r[10] != formula_price:
            del formulas["K"]
        if r[12] != ("Sales manager" if r[11] < 0.24 else "None"):
            del formulas["M"]
        cells = []
        for j, v in enumerate(r):
            c = chr(65 + j)
            if v == "":
                continue
            if isinstance(v, date):
                cells.append(cell(f"{c}{i}", (v - date(1899, 12, 30)).days, style=2))
            else:
                cells.append(cell(f"{c}{i}", v, formulas.get(c), style={"J": 3, "L": 3}.get(c, 0)))
        lines.append((i, cells))
    return sheet_xml(lines, '<cols><col min="1" max="15" width="15" customWidth="1"/></cols>')


def lists():
    lines = [(1, [cell("A1", "Product line", style=1), cell("B1", "Markup", style=1), cell("E1", "Lowest margin", style=1)])]
    for i, (k, v) in enumerate(MARKUP.items(), 2):
        lines.append((i, [cell(f"A{i}", k), cell(f"B{i}", v, style=3)] + ([cell("E2", 0.24, style=3)] if i == 2 else [])))
    return sheet_xml(lines)


def main():
    ns = "http://schemas.openxmlformats.org"
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    parts = {
        "[Content_Types].xml": f'{head}<Types xmlns="{ns}/package/2006/content-types"><Default Extension="rels" ContentType='
        '"application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{kind}.sheet.main+xml"/><Override PartName="/xl/styles.xml" '
        f'ContentType="{kind}.styles+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType='
                                                       f'"{kind}.worksheet+xml"/>' for i in (1, 2)) + "</Types>",
        "_rels/.rels": f'{head}<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="rId1" '
        f'Type="{ns}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{head}<workbook xmlns="{ns}/spreadsheetml/2006/main" xmlns:r="{ns}/officeDocument/2006/'
        'relationships"><sheets><sheet name="Quotes" sheetId="1" r:id="rId1"/><sheet name="Lists" sheetId="2" r:id="rId2"/>'
        "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'{head}<Relationships xmlns="{ns}/package/2006/relationships">'
        + "".join(f'<Relationship Id="rId{i}" Type="{ns}/officeDocument/2006/relationships/worksheet" '
                  f'Target="worksheets/sheet{i}.xml"/>' for i in (1, 2))
        + f'<Relationship Id="rId3" Type="{ns}/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'{head}<styleSheet xmlns="{ns}/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        '</fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/>'
        '</fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
        '</cellStyleXfs><cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        '<xf numFmtId="9" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        "xl/worksheets/sheet1.xml": quotes(), "xl/worksheets/sheet2.xml": lists(),
    }
    path = Path(__file__).parents[1] / "src" / "sheetrules" / "sample.xlsx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text, zipfile.ZIP_DEFLATED)
    print(path, path.stat().st_size)


if __name__ == "__main__":
    main()
