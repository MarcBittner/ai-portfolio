from tsas import domain


def judge(c: domain.Criterion, cell: dict | None) -> tuple[str, str]:
    if cell is None:
        return "review", "not stated in the note, or not supported by a quote"
    v = cell["value"]
    if c.want is not None:
        return ("pass", "none recorded") if v is c.want else ("fail", "anticoagulant therapy recorded")
    if (c.lo is not None and v < c.lo) or (c.hi is not None and v > c.hi):
        return "fail", f"{v:g} is outside {c.label.lower()}"
    return "pass", f"{v:g}"


def screen(fields: dict) -> dict:
    rows = []
    for c in domain.CRITERIA:
        status, why = judge(c, fields.get(c.field))
        rows.append({"criterion": c.id, "label": c.label, "status": status, "why": why,
                     "quote": (fields.get(c.field) or {}).get("quote", "")})
    states = {r["status"] for r in rows}
    decision = "ineligible" if "fail" in states else "needs-review" if "review" in states else "eligible"
    return {"decision": decision, "rows": rows}
