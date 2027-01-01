"""What a person can do: bring a feed up to date, answer a question, let news arrive, send."""

import copy
from datetime import date

from . import draft
from .rules import Desk
from .tables import LABELS, load, rows, write


class Refused(Exception):
    def __init__(self, text: str, problems: list[str] | None = None):
        super().__init__(" ".join([text, *(problems or [])]))
        self.text, self.problems = text, problems or []


def pick(items, **want):
    got = next((x for x in items if all(x[k] == v for k, v in want.items())), None)
    if got is None:
        raise Refused(f"There is no {' '.join(str(v) for v in want.values())} here. Reload the page and try again.")
    return got


def act(raw: dict, action: dict) -> tuple[dict, str]:
    good, tables = load(raw)
    ws = copy.deepcopy(good.model_dump())
    today = date.fromisoformat(ws["now"][:10])
    do = action.get("do")

    def save(name):
        ws["tables"][name] = write(name, tables[name])

    if do == "sync":
        name = action.get("feed")
        if not isinstance(name, str) or name not in ws["feeds"]:
            raise Refused("There is no such feed.")
        feed = ws["feeds"][name]
        new = rows(name, feed["pending"])
        key = "email" if name == "people" else "id"
        fresh = {r[key] for r in new}
        tables[name] = [r for r in tables[name] if r[key] not in fresh] + new
        save(name)
        feed |= {"pending": "", "synced": ws["now"]}
        return ws, f"{LABELS[name]} is up to date. {len(new)} new row{'' if len(new) == 1 else 's'}."
    if do == "answer":
        a, b, same = action.get("a"), action.get("b"), action.get("same")
        known = {r.key for r in Desk(raw).matching.records}
        if not isinstance(same, bool) or not {a, b} <= known if all(isinstance(x, str) for x in (a, b)) else True:
            raise Refused("That question is no longer open.")
        if not any({x["a"], x["b"]} == {a, b} for x in ws["answers"]):
            ws["answers"].append({"a": a, "b": b, "same": same})
        return ws, "Noted: same company." if same else "Noted: two companies."
    if do == "undo":
        i = action.get("index")
        if type(i) is not int or not 0 <= i < len(ws["answers"]):
            raise Refused("That answer is already gone.")
        ws["answers"].pop(i)
        return ws, "The answer is taken back."
    if do == "close_ticket":
        t = pick(tables["support"], id=action.get("ticket"))
        t["status"] = "closed"
        save("support")
        return ws, f"Ticket {t['id']} is closed."
    if do not in ("switch", "ticket", "opt_out", "deal"):
        raise Refused("There is no such action.")
    m = pick(tables["messages"], id=action.get("message"))
    if do == "switch":
        if action.get("play") not in ("renew", "expand", "intro"):
            raise Refused("There is no such message type.")
        ws["switches"][m["id"]] = action["play"]
        return ws, f"{m['id']} now carries another message."
    if do == "ticket":
        taken = {t["id"] for t in tables["support"]}
        new = next(i for n in range(1, 10_000) if (i := f"T-NEW-{n}") not in taken)
        tables["support"].append({"id": new, "name": m["company"], "domain": m["domain"] or m["email"], "severity": "p1",
                                  "status": "open", "opened": today})
        save("support")
        return ws, f"Ticket {new} (P1) was opened at {m['company']}."
    if do == "opt_out":
        p = pick(tables["people"], email=m["email"])
        p["status"] = "unsubscribed"
        save("people")
        return ws, f"{p['name']} opted out."
    desk = Desk(raw)
    group = desk.matching.groups[desk.node[m["id"]].group]
    own = next((r.id for r in group if r.system == "crm"), None)
    if own is None:
        own = f"C-NEW-{m['id']}"
        tables["crm"].append({"id": own, "name": m["company"], "domain": m["domain"] or m["email"], "owner": "Kim Sato"})
    c = pick(tables["crm"], id=own)
    c |= {"deal_stage": "Discovery", "deal_activity": today}
    save("crm")
    return ws, f"{c['owner'] or 'A rep'} opened a deal at {m['company']}."


def send(raw: dict, message: str, seen: str, text: str) -> tuple[dict, dict, bool]:
    """Decide once more on what the systems say now. Only the verdict the person saw may go out."""
    desk = Desk(raw)
    done = desk.sent.get(message)
    ws = desk.ws.model_dump()
    if done:
        return ws, done.model_dump(), True
    m = pick(desk.view()["messages"], id=message)
    if m["status"] != "send":
        raise Refused(f"Not sent. Since you read it, something changed: {m['why']}")
    if m["seen"] != seen:
        raise Refused("Not sent. The facts behind this message changed since you read it. Read the new text first.")
    if wrong := draft.faults(text, m):
        raise Refused("Not sent. The text did not pass the check.", wrong)
    row = pick(desk.messages, id=message)
    entry = {"message": message, "company": row["company"], "domain": row["domain"] or row["email"], "email": row["email"],
             "play": m["play"], "text": text, "at": ws["now"]}
    ws["sent"].append(entry)
    return ws, entry, False
