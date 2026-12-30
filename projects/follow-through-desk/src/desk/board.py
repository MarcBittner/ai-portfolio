"""Work list, bottlenecks, leadership brief, follow-up drafts and exports. All figures are counted here; no model is involved."""

import csv
import hashlib
import io
from datetime import date, timedelta

from .reader import YOU, read_note

CROWDED = 3


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%a} {d:%b} {d.day}"


def apply_edits(items: list[dict], edits: dict) -> None:
    for item in items:
        e = edits.get(item["id"], {})
        for key in ("owner", "due"):
            if key in e:
                item[key] = e[key]
        item["done"] = bool(e.get("done"))


def bottlenecks(items: list[dict], start: date) -> list[dict]:
    open_items = [i for i in items if not i["done"]]
    week_end = (start + timedelta(days=6 - start.weekday())).isoformat()
    found = []
    for i in open_items:
        if not i["owner"]:
            found.append({"kind": "No owner", "ids": [i["id"]], "text": f"Nobody holds: {i['title']}."})
        if i["due"] and i["due"] < start.isoformat():
            found.append({"kind": "Late", "ids": [i["id"]], "text": f"{i['title']} was due {_day(i['due'])}."})
    for i in open_items:
        if not i["waiting_on"]:
            continue
        theirs = [o for o in open_items if o["owner"] == i["waiting_on"] and o["id"] != i["id"]]
        who = i["owner"] or "Nobody yet"
        text = f"{who} cannot finish '{i['title']}' until {i['waiting_on']} delivers."
        dates = sorted(o["due"] for o in theirs if o["due"])
        if not theirs:
            text += f" Nothing on the list says {i['waiting_on']} is doing it."
        elif i["due"] and dates and dates[0] > i["due"]:
            text += f" {i['waiting_on']}'s first date, {_day(dates[0])}, is after it is due."
        found.append({"kind": "Waiting", "ids": [i["id"]] + [o["id"] for o in theirs], "text": text})
    for owner in sorted({i["owner"] for i in open_items if i["owner"]}):
        week = [i for i in open_items if i["owner"] == owner and i["due"] and i["due"] <= week_end]
        if len(week) >= CROWDED:
            text = f"{owner} holds {len(week)} items due by {_day(week_end)}. Move one or move a date."
            found.append({"kind": "Overloaded", "ids": [i["id"] for i in week], "text": text})
    return found


def questions(items: list[dict]) -> list[str]:
    out = []
    for i in items:
        if i["done"]:
            continue
        missing = [w for w, ok in (("who owns it", i["owner"]), ("when it is due", i["due"])) if not ok]
        if missing:
            out.append(f"{i['title']}: {' and '.join(missing)}?")
    return out


def brief(items: list[dict], stuck: list[dict], start: date) -> str:
    open_items = [i for i in items if not i["done"]]
    lines = [f"Operations brief, week of {_day(start.isoformat())}", ""]
    lines.append(f"{len(open_items)} open, {len(items) - len(open_items)} done, {len(stuck)} things in the way.")
    lines += ["", "In the way:"] + [f"- {s['text']}" for s in stuck] if stuck else ["", "Nothing is in the way."]
    ask = questions(items)
    if ask:
        lines += ["", "I need an answer on:"] + [f"- {q}" for q in ask]
    dated = sorted((i for i in open_items if i["due"]), key=lambda i: i["due"])
    if dated:
        lines += ["", "Next dates:"] + [f"- {_day(i['due'])}: {i['title']} ({i['owner'] or 'no owner'})" for i in dated[:5]]
    return "\n".join(lines)


def follow_ups(items: list[dict]) -> list[dict]:
    out = []
    open_items = [i for i in items if not i["done"]]
    for owner in sorted({i["owner"] for i in open_items if i["owner"] and i["owner"] != YOU}):
        lines = [f"Hi {owner}, here is what I have for you:"]
        for i in (x for x in open_items if x["owner"] == owner):
            when = f"due {_day(i['due'])}" if i["due"] else "no date yet, when can you have it?"
            held = f", waiting on {i['waiting_on']}" if i["waiting_on"] else ""
            lines.append(f"- {i['title']} ({when}{held})")
        for i in (x for x in open_items if x["waiting_on"] == owner and x["owner"] != owner):
            lines.append(f"{i['owner'] or 'The team'} is waiting on you for: {i['title']}.")
        lines.append("Reply with anything that is stuck.")
        text = "\n".join(lines)
        out.append({"owner": owner, "text": text, "stamp": hashlib.sha256(text.encode()).hexdigest()[:12]})
    return out


def plan(note: str, start: date, team: list[str], edits: dict, approved: dict) -> dict:
    items, other = read_note(note, start, team)
    apply_edits(items, edits)
    stuck = bottlenecks(items, start)
    drafts = follow_ups(items)
    for d in drafts:
        # An approval is for one exact wording: change the work and it has to be read again.
        d["approved"] = approved.get(d["owner"]) == d["stamp"]
    return {
        "items": items,
        "not_work": other,
        "bottlenecks": stuck,
        "questions": questions(items),
        "brief": brief(items, stuck, start),
        "messages": drafts,
        "team": team + [YOU],
    }


def _cell(value: str) -> str:
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def to_csv(result: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Task", "Owner", "Due", "Area", "Waiting on", "Status", "From the note"])
    for i in result["items"]:
        row = [i["title"], i["owner"], i["due"], i["area"], i["waiting_on"], "Done" if i["done"] else "Open", i["source"]]
        w.writerow([_cell(v) for v in row])
    return out.getvalue()


def to_hook(result: dict) -> dict:
    return {"messages": [{"to": m["owner"], "text": m["text"]} for m in result["messages"] if m["approved"]]}
