"""What the visitor gets out of a run: the supplier table, the answer lines and the list of duties."""

import csv
import io

from . import docx, judge

WHO = {
    "notice": ("Security manager", "Within {hours} hours of every break-in"),
    "delete": ("Records team", "Within {days} days of each matter's end"),
    "audit_report": ("Security manager", "Before each report turns {months} months old"),
    "mfa": ("IT operations", "Always"),
    "devices": ("IT operations", "Always"),
    "encrypt_transit": ("IT operations", "Always"),
    "encrypt_rest": ("IT operations", "Always"),
    "location": ("IT operations", "Always"),
    "sub_list": ("Security manager", "When the client asks"),
    "sub_terms": ("Office of the general counsel", "Before a supplier starts work"),
    "training": ("Human resources", "Every {months} months"),
    "screening": ("Human resources", "Before first access"),
    "patching": ("IT operations", "Within {days} days of each critical flaw"),
    "incident_test": ("Security manager", "Every {months} months"),
    "pentest": ("Security manager", "Every {months} months"),
    "logs": ("IT operations", "Keep for {months} months"),
    "leaver": ("Human resources and IT", "Within {hours} hours of a person leaving"),
    "ai": ("Every lawyer and staff member", "Before any paper is put into such a tool"),
}
CHOICES = {"accept": "Accept", "wording": "Accept with this wording", "later": "Cannot accept yet"}


def proposed(rule: dict) -> str:
    """The choice the page suggests; a person still decides."""
    if rule["status"] == judge.MET:
        return "accept"
    return "wording" if rule["topic"] == "delete" and rule["wording"] else "later"


def line(rule: dict, decision: dict | None) -> str:
    if rule["status"] == judge.MET:
        return "Accept"
    if not decision:
        return "Open: a person decides"
    if decision["choice"] == "later":
        return f"Cannot accept yet, by {judge.nice(decision['by'])}"
    return CHOICES[decision["choice"]]


def open_numbers(result: dict, approvals: dict) -> list[str]:
    return [r["number"] for r in result["rules"] if r["status"] != judge.MET and r["number"] not in approvals]


def supplier_table(result: dict, facts: dict) -> list[dict]:
    today, rows = judge.day(facts["today"]), []
    for key in result["ticked"]:
        s = facts["suppliers"][key]
        depends = [r for r in result["rules"] if key in r["depends"]]
        causes = [r for r in result["rules"] if key in r["causes"]]
        level = "Highest" if causes else "High" if s["stores_documents"] else "Normal"
        months = 6 if level == "Highest" else 12
        due = judge.add_months(judge.day(s["last_review"]), months)
        rows.append({
            "id": key, "name": s["name"], "holds": s["holds"], "level": level, "depends": len(depends),
            "open": [f"{r['number']} {r['title']}" for r in causes],
            "review": f"{judge.nice(due)}{' (overdue)' if due < today else ''}",
            "rank": (-sum(r["status"] == judge.NOT_MET for r in causes) * (not s["locked"]),
                     -sum(r["status"] == judge.NOT_MET for r in causes), -len(causes), -len(depends)),
        })
    rows.sort(key=lambda row: row["rank"])
    for row in rows:
        del row["rank"]
    return rows


def start_with(result: dict, facts: dict, table: list[dict]) -> str:
    if not table or not table[0]["open"]:
        return "No ticked supplier makes a rule fail."
    key, name = table[0]["id"], table[0]["name"]
    rule = next(r for r in result["rules"] if key in r["causes"])
    head = f"Start with {name}: rule {rule['number']} ({rule['title'].lower()}) is open because of it."
    link = next((c for c in rule["chain"] if c["supplier"] == key), None)
    if link and link["contract"] is not None and link["limit"] > link["firm"]:
        return (f"{head} Its {link['contract']}-hour notice is the reason; a clause of "
                f"{link['limit'] - link['firm']} hours would close it.")
    return f"{head} {rule['reason']}"


def answer_docx(result: dict, facts: dict, approvals: dict) -> bytes:
    paragraphs = [("Title", "Answer to your security rules for outside law firms"),
                  ("Normal", f"Prepared and approved line by line, {judge.nice(facts['today'])}. "
                             "All names and figures are made up for a demonstration.")]
    for rule in result["rules"]:
        decision = approvals.get(rule["number"])
        paragraphs.append(("Heading1", f"Rule {rule['number']}: {rule['title']}"))
        paragraphs.append(("Normal", line(rule, decision) + "."))
        if decision and decision["choice"] == "wording":
            paragraphs.append(("Normal", "Our wording: " + rule["wording"]))
    for item in result["set_aside"]:
        paragraphs.append(("Heading1", f"Rule {item['number']}: not counted"))
        paragraphs.append(("Normal", item["reason"].replace("the firm's matter list", "our matter list")))
    return docx.write(paragraphs)


def _cell(value: str) -> str:
    # A spreadsheet runs a cell that starts like a formula.
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def duties_csv(result: dict, approvals: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Rule", "Duty", "Who", "By when", "Approved by", "Reason"])
    for rule in result["rules"]:
        decision = approvals.get(rule["number"], {})
        if rule["status"] != judge.MET and decision.get("choice") not in ("accept", "wording"):
            continue
        who, when = WHO.get(rule["topic"], (decision.get("name", ""), "As the rule says"))
        duty = rule["wording"] if decision.get("choice") == "wording" else rule["duty"]
        writer.writerow([_cell(c) for c in (rule["number"], duty, who, when.format_map(rule["values"]),
                                            decision.get("name", ""), decision.get("reason", ""))])
    return out.getvalue()
