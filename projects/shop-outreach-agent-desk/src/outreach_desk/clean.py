import re
from datetime import date, datetime

SAMPLE = """name,phone,last_visit,system_age,equipment,notes
 Dana  Ruiz ,(555) 010-2231,03/14/2023,14,AC Unit,annual tune-up
dana ruiz,555-010-2231,2023-03-14,14,ac unit,duplicate of row 1
Sam Okafor,5550104410,11/02/2022,,Furnace,
Priya Nair,+1 555 010 7788,2024-06-01,9,Water Heater,estimate sent 2024-06-03
Lee Chen,12345,2024-02-30,7,AC Unit,bad phone and bad date
Marta Vega,555.010.9902,Jan 9 2021,19,Furnace,"do not text, call only"
"""

DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%b %d %Y", "%B %d %Y")


def parse_date(s: str) -> date | None:
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s.strip(), f).date()
        except ValueError:
            continue
    return None


def normalize_phone(s: str) -> str | None:
    d = re.sub(r"\D", "", s)
    if len(d) == 11 and d[0] == "1":
        d = d[1:]
    return f"+1{d}" if len(d) == 10 else None


def split_csv(text: str) -> list[list[str]]:
    rows = []
    for line in text.strip().splitlines():
        out, cur, q = [], "", False
        for ch in line:
            if ch == '"':
                q = not q
            elif ch == "," and not q:
                out.append(cur)
                cur = ""
            else:
                cur += ch
        out.append(cur)
        rows.append(out)
    return rows


def clean(text: str) -> dict:
    rows = split_csv(text)
    if not rows or len(rows[0]) < 3:
        return {"customers": [], "rejected": [], "merged": []}
    head = [h.strip().lower() for h in rows[0]]
    good, rejected, merged, seen = [], [], [], {}
    for n, r in enumerate(rows[1:], start=2):
        rec = dict(zip(head, r, strict=False))
        name = " ".join(rec.get("name", "").split()).title()
        phone = normalize_phone(rec.get("phone", ""))
        visit = parse_date(rec.get("last_visit", ""))
        problems = []
        if not name:
            problems.append("no name")
        if not phone:
            problems.append(f"phone '{rec.get('phone', '').strip()}' is not a 10-digit number")
        if not visit:
            problems.append(f"date '{rec.get('last_visit', '').strip()}' is not a real date")
        if problems:
            rejected.append({"row": n, "why": "; ".join(problems)})
            continue
        if phone in seen:
            merged.append({"row": n, "into_row": seen[phone], "why": "same phone number"})
            continue
        seen[phone] = n
        age = rec.get("system_age", "").strip()
        notes = rec.get("notes", "").strip()
        good.append({
            "row": n, "name": name, "phone": phone, "last_visit": visit.isoformat(),
            "system_age": int(age) if age.isdigit() else None,
            "equipment": " ".join(rec.get("equipment", "").split()).title() or "Unknown",
            "notes": notes, "do_not_text": bool(re.search(r"do not text|no texts|call only", notes, re.I)),
        })
    return {"customers": good, "rejected": rejected, "merged": merged}
