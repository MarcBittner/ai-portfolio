"""Turns the CSV export of an issue tracker, or a spreadsheet, into a plan."""
import csv
import io
import math
from collections import Counter
from datetime import date

from .model import MAX_AHEAD, Plan, to_index

MAX_ITEMS = 30
COLUMNS = {
    "id": ("id", "key", "identifier"), "title": ("title", "summary", "name"), "status": ("status", "state"),
    "days": ("estimate", "days", "points", "story points"), "owner": ("assignee", "owner"),
    "reviewer": ("reviewer",), "promise": ("project", "promise", "epic"), "area": ("labels", "label", "area"),
    "due": ("due date", "due"), "started": ("started", "started at"), "completed": ("completed", "completed at"),
    "after": ("blocked by", "after", "waits for"),
}
DONE = {"done", "completed", "closed", "released"}
NOT_PLANNED = {"backlog", "canceled", "cancelled", "duplicate", "triage"}

EXAMPLE = """ID,Title,Status,Estimate,Assignee,Project,Labels,Due Date,Started,Completed,Blocked by
RM-41,Read card disputes from the new feed,In Progress,4,Lena,Dispute spike alert,event pipeline,2027-02-05,2027-01-07,,
RM-42,Spike rule per merchant class,Todo,3,Omar,Dispute spike alert,alert rules,2027-02-05,,,RM-41
RM-43,Alert page for disputes,Todo,4,Jun,Dispute spike alert,case screen,2027-02-05,,,
RM-44,Weekly late-payer table,Todo,5,Lena,Late-payer report,event pipeline,2027-02-12,,,
RM-45,Report page with filters,Todo,4,Jun,Late-payer report,case screen,2027-02-12,,,RM-44
RM-46,Dark mode for the case screen,Backlog,3,,,case screen,,,,
RM-30,Alert inbox,Done,3,Jun,Inbox,case screen,2026-12-18,2026-12-01,2026-12-04,
RM-31,Merge duplicate alerts,Done,2,Omar,Inbox,alert rules,2026-12-18,2026-12-02,2026-12-03,
RM-32,Shop age in rule inputs,Done,1,Lena,Inbox,event pipeline,2026-12-18,2026-12-07,2026-12-07,
RM-33,Quiet hours,Done,2,Omar,Inbox,alert rules,2026-12-18,2026-12-04,2026-12-08,
RM-34,Case notes,Done,3,Jun,Inbox,case screen,2026-12-18,2026-12-07,2026-12-11,
RM-35,Backfill of shop classes,Done,2,Lena,Inbox,event pipeline,2026-12-18,2026-12-08,2026-12-09,
RM-36,Rota for alert owners,Done,2,Omar,Inbox,alert rules,2026-12-18,2026-12-09,2026-12-14,
RM-37,Reason text on alerts,Done,1,Jun,Inbox,case screen,2026-12-18,2026-12-14,2026-12-14,
RM-38,Nightly job moved to the stream,Done,3,Lena,Inbox,event pipeline,2026-12-18,2026-12-10,2026-12-16,
"""


class Unreadable(ValueError):
    pass


def _rows(text: str) -> list[dict]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise Unreadable("The list is empty. Paste a CSV with a header row.")
    head = text.split("\n", 1)[0]
    table = list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=head.count)))
    names = [h.strip().lower() for h in table[0]]
    where = {k: next((names.index(a) for a in aliases if a in names), None) for k, aliases in COLUMNS.items()}
    missing = [label for k, label in (("title", "Title"), ("owner", "Assignee"), ("days", "Estimate"),
                                      ("promise", "Project"), ("due", "Due Date")) if where[k] is None]
    if missing:
        raise Unreadable(f"The header row has no column for: {', '.join(missing)}.")
    return [{"row": n, **{k: r[i].strip() if i is not None and i < len(r) else "" for k, i in where.items()}}
            for n, r in enumerate(table[1:], 2) if any(c.strip() for c in r)]


def _number(r: dict) -> float | None:
    if not r["days"]:
        return None
    try:
        n = float(r["days"].replace(",", "."))
    except ValueError:
        n = math.nan
    if not math.isfinite(n):
        raise Unreadable(f'Row {r["row"]} ({r["title"][:60]}): the estimate "{r["days"][:30]}" is not a number.')
    return n


def _date(r: dict, key: str) -> date | None:
    text = r[key]
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    try:
        day, month, year = (int(n) for n in text.split("/"))
        return date(year, month, day)
    except ValueError:
        raise Unreadable(f'Row {r["row"]} ({r["title"][:60]}): the date "{text[:30]}" is not written as 2027-02-05 or '
                         "05/02/2027 (day first).") from None


def read(text: str, old: Plan, today: date) -> tuple[Plan, dict]:
    try:
        rows = _rows(text)
    except csv.Error as e:
        raise Unreadable(f"This is not a readable CSV: {e}.") from None
    due: dict[str, date] = {}
    for r in rows:
        d = _date(r, "due")
        if d and r["promise"] and r["status"].lower() not in DONE | NOT_PLANNED:
            due[r["promise"]] = max(d, due.get(r["promise"], d))
    work, finished, skipped = [], [], []
    for r in rows:
        days, state = _number(r), r["status"].lower()
        label = f"Row {r['row']} ({r['title'][:60]})"
        if state in DONE:
            first, last = _date(r, "started"), _date(r, "completed")
            if days and days > 0 and first and last and last >= first:
                finished.append({"title": r["title"][:120], "estimate": days,
                                 "actual": max(1, to_index(first, last) + 1), "owner": r["owner"], "area": r["area"]})
            else:
                skipped.append(f"{label}: finished, but without an estimate or a start and end")
            continue
        p = r["promise"]
        reason = (f"status {r['status']}" if state in NOT_PLANNED else "no title" if not r["title"]
                  else "no estimate" if days is None else "the estimate must be above 0" if days <= 0
                  else "the estimate is above 60" if days > 60
                  else "no assignee" if not r["owner"] else "no project" if not p
                  else f'project "{p[:60]}" has no due date' if p not in due
                  else f'the due date of project "{p[:60]}" is before {today}' if due[p] < today
                  else f'the due date of project "{p[:60]}" is more than {MAX_AHEAD} working days away'
                  if to_index(today, due[p]) > MAX_AHEAD else None)
        if reason:
            skipped.append(f"{label}: {reason}")
        else:
            work.append({**r, "days": days, "id": (r["id"] or f"row-{r['row']}")[:40],
                         "area": (r["area"].split(",")[0].strip() or "general")[:40]})
    if not work:
        raise Unreadable("There is no open work in this list. " + " | ".join(skipped[:5]))
    if len(work) > MAX_ITEMS:
        raise Unreadable(f"The list has {len(work)} open items. This tool plans up to {MAX_ITEMS}: leave out later work.")
    return _plan(work, finished, due, old, today), {"work": len(work), "finished": len(finished), "skipped": skipped[:40]}


def _plan(work: list[dict], finished: list[dict], due: dict, old: Plan, today: date) -> Plan:
    names = list(dict.fromkeys(n for w in work for n in (w["owner"], w["reviewer"]) if n))
    if len(names) < 2:
        names += [n for n in dict.fromkeys(f["owner"] for f in finished) if n and n not in names]
    if len(names) < 2:
        raise Unreadable("The list names only one person. A plan needs at least two people, because nobody reviews "
                         "their own work.")
    known = {p.name: p for p in old.people}
    people = []
    for n in names:
        areas = [w["area"] for w in work if w["owner"] == n]
        areas += [a for f in finished if f["owner"] == n and (a := f["area"].split(",")[0].strip()[:40])]
        was = known.get(n)
        people.append({"name": n, "knows": list(dict.fromkeys([*(was.knows if was else []), *areas]))[:20],
                       "away": [a.model_dump() for a in was.away] if was else []})
    knows = {p["name"]: p["knows"] for p in people}
    load = Counter(w["reviewer"] for w in work if w["reviewer"])
    ids = {w["id"] for w in work}
    promises = list(dict.fromkeys(w["promise"] for w in work))
    items = []
    for w in work:
        reviewer = w["reviewer"]
        if not reviewer:
            reviewer = min((n for n in names if n != w["owner"]), key=lambda n: (w["area"] not in knows[n], load[n]))
            load[reviewer] += 1
        after = [a for a in (x.strip() for x in w["after"].replace(";", ",").split(",")) if a in ids and a != w["id"]]
        items.append({"id": w["id"], "title": w["title"][:120], "promise": f"p{promises.index(w['promise']) + 1}",
                      "area": w["area"], "owner": w["owner"], "reviewer": reviewer, "days": w["days"], "after": after})
    return Plan.model_validate({
        "today": today, "hold_at": old.hold_at, "review_days": old.review_days, "support_share": old.support_share,
        "learning_factor": old.learning_factor, "people": people, "items": items,
        "support": [s.model_dump() for s in old.support if s.person in names],
        "promises": [{"id": f"p{n}", "name": p[:120], "to": "Stakeholder", "due": due[p]}
                     for n, p in enumerate(promises, 1)],
        "history": [{k: f[k] for k in ("title", "estimate", "actual")} for f in finished if f["estimate"] <= 100][-300:],
    })
