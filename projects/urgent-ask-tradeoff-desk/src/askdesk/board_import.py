"""Reads an Azure Boards query exported as CSV. Features become commitments, their open tasks become the work."""
import csv
import io
import math
from datetime import date, datetime

from .model import DISCIPLINES, Plan

NEEDED = ["ID", "Work Item Type", "Title", "Parent", "Area Path", "Remaining Work", "Target Date"]
PARENTS = {"feature", "epic", "user story", "product backlog item", "requirement"}
FINISHED = {"closed", "done", "removed", "resolved", "completed"}
WORDS = {"data": "Data", "analytics": "Data", "application": "Applications", "apps": "Applications",
         "identity": "Identity", "security": "Security", "infra": "Infrastructure", "platform": "Infrastructure",
         "workplace": "Workplace", "endpoint": "Workplace"}

EXAMPLE = r"""ID,Work Item Type,Title,Assigned To,State,Area Path,Priority,Remaining Work,Parent,Target Date,Tags
5100,Feature,Rate filing workspace in Databricks,,Active,Cloud,1,,,2/5/2027,fixed-date
5101,Task,Unity Catalog grants per state,,Active,Cloud\Data,1,32,5100,,
5102,Task,Okta group per filing team,Nadia,New,Cloud\Identity,1,18,5100,,
5103,Task,Workspace module in CloudFormation,,New,Cloud\Infrastructure,1,20,5100,,after-5102
5200,Feature,Retire the shared admin account,,Active,Cloud,2,,,2/12/2027,
5201,Task,Break-glass accounts and policy,,New,Cloud\Identity,2,24,5200,,
5202,Task,Alert on every use,,New,Cloud\Security,2,12,5200,,after-5201
5300,Feature,Power BI usage report for members,,Active,Cloud,3,,,2/26/2027,
5301,Task,Model and refresh,,Active,Cloud\Data,3,28,5300,,
5302,Task,Embed in the member portal,,New,Cloud\Applications,3,26,5300,,after-5301
5303,Task,Old prototype,,Closed,Cloud\Applications,3,0,5300,,
"""


def when(text: str) -> date | None:
    text = text.strip().split(" ")[0].split("T")[0]
    for form in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, form).date()
        except ValueError:
            continue
    return None


def discipline(area: str) -> str | None:
    """The deepest part of the area path that names a discipline."""
    for part in reversed(area.replace("/", "\\").split("\\")):
        for word, name in WORDS.items():
            if any(w.startswith(word) for w in part.lower().split()):
                return name
    return None


def number(text: str) -> float | None:
    try:
        n = float(text.replace(",", ""))
    except ValueError:
        return None
    return n if math.isfinite(n) else None


def read(text: str) -> list[dict]:
    text = text.lstrip("\ufeff").strip()
    if "\x00" in text or not text:
        raise ValueError("There is no text to read. Paste the CSV with its header line.")
    first = text.splitlines()[0]
    try:
        reader = csv.DictReader(io.StringIO(text), delimiter=max(",;\t", key=first.count), restval="")
        header = [h.strip() for h in reader.fieldnames or []]
        gone = [h for h in NEEDED if h not in header]
        if gone:
            raise ValueError(f"The header line has no {', '.join(gone)}. Add the missing columns to the query and "
                             "export it again.")
        reader.fieldnames = header
        return [{k: (v or "").strip() for k, v in row.items() if k} | {"row": n} for n, row in enumerate(reader, 2)]
    except csv.Error as e:
        raise ValueError(f"This is not readable as CSV: {e}.") from e


def load(plan: Plan, text: str) -> dict:
    rows = read(text)
    skipped, notes = [], []

    def skip(row, reason):
        skipped.append({"row": row["row"], "title": row["Title"] or row["ID"], "reason": reason})

    seen, features, finished = set(), {}, set()
    open_rows = []
    for r in rows:
        if r.get("State", "").lower() in FINISHED:
            finished.add(r["ID"])
        elif not r["ID"] or not r["Title"]:
            skip(r, "It has no ID or no title.")
        elif r["ID"] in seen:
            skip(r, f"ID {r['ID']} is in the file twice.")
        else:
            seen.add(r["ID"])
            open_rows.append(r)
    for r in open_rows:
        if r["Work Item Type"].lower() in PARENTS:
            if due := when(r["Target Date"]):
                features[r["ID"]] = {"row": r, "due": due, "tasks": []}
            else:
                skip(r, "It has no readable Target Date.")

    staff = {p.name.lower(): p for p in plan.people}
    for r in open_rows:
        if r["Work Item Type"].lower() in PARENTS:
            continue
        hours, area = number(r["Remaining Work"] or r.get("Original Estimate", "")), discipline(r["Area Path"])
        if r["Parent"] not in features:
            skip(r, f"Its parent {r['Parent'] or '(none)'} is not an open item with a date in this file.")
        elif not area:
            skip(r, f"Area Path {r['Area Path']} names none of {', '.join(DISCIPLINES)}.")
        elif hours is None or hours <= 0:
            skip(r, "It has no Remaining Work, so it cannot be planned.")
        else:
            name = r.get("Assigned To", "").split("<")[0].strip()
            person = staff.get(name.lower())
            if name and not person:
                notes.append(f"{name} is not on the team here, so {r['Title']} is open to anyone qualified.")
            elif person and person.skills.get(area) != "qualified":
                notes.append(f"{name} is not qualified in {area}, so {r['Title']} is open to anyone who is.")
                person = None
            features[r["Parent"]]["tasks"].append(
                {"id": r["ID"], "title": r["Title"], "discipline": area, "hours": math.ceil(hours),
                 "after": waits(r), "assignee": person.id if person else None})

    usable = {}
    for iid, f in features.items():
        if f["tasks"]:
            usable[iid] = f
        else:
            skip(f["row"], "It has no open task that can be planned.")
    if not usable:
        why = f" Row {skipped[0]['row']}: {skipped[0]['reason']}" if skipped else ""
        raise ValueError(f"No open feature with a date and sized tasks was found.{why}")
    known = set(usable) | {t["id"] for f in usable.values() for t in f["tasks"]}
    for f in usable.values():
        for t in f["tasks"]:
            for a in [a for a in t["after"] if a not in known]:
                t["after"].remove(a)
                if a not in finished:
                    notes.append(f"{t['title']} waits for {a}, which was not loaded. The wait was dropped.")

    ordered = sorted(usable.items(), key=lambda kv: (number(kv[1]["row"].get("Stack Rank", "")) or 0,
                                                     number(kv[1]["row"].get("Priority", "")) or 99,
                                                     kv[1]["row"]["row"]))
    items = [{"id": iid, "title": f["row"]["Title"], "due": f["due"].isoformat(), "tasks": f["tasks"],
              "fixed": "fixed-date" in tags(f["row"])} for iid, f in ordered]
    new = Plan.model_validate(plan.model_dump(mode="json") | {"items": items, "partners": [], "pairings": []})
    return {"plan": new.model_dump(mode="json"), "skipped": skipped, "notes": notes, "finished": len(finished)}


def tags(row: dict) -> list[str]:
    return [t.strip().lower() for t in row.get("Tags", "").replace(",", ";").split(";") if t.strip()]


def waits(row: dict) -> list[str]:
    return [t.removeprefix("after-") for t in tags(row) if t.startswith("after-")]
