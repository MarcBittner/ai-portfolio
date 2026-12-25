"""Readiness rules, wave plan, after-move reconciliation and access by role."""

import re

from .data import BY_ID, ITEMS, MOVE_NIGHTS, PEOPLE, ROLE_GROUPS, Person

MAILBOX_LIMIT_GB = 50
PATH_LIMIT = 400
BAD_CHARS = re.compile(r'["*:<>?\\|]')

RULES = {
    "mfa": ("blocks", "No multi-factor sign-in", "Enrol an authenticator before the account is created"),
    "mailbox": ("blocks", "Mailbox over the 50 GB plan limit", "Assign a larger mailbox plan or archive old mail"),
    "script": ("blocks", "Apps Script does not run in Microsoft 365", "Rebuild in Power Automate and test with the owner"),
    "badname": ("blocks", "File name has characters SharePoint rejects", "Rename before the copy"),
    "longpath": ("blocks", "Path longer than 400 characters", "Shorten the folder names"),
    "orphan": ("blocks", "Owner has left the company", "Transfer ownership to the team lead"),
    "clash": ("blocks", "Address used twice", "Keep the group, remove the user alias"),
    "form": ("check", "Google Forms do not convert", "Recreate in Microsoft Forms and resend the link"),
    "external": ("check", "Shared outside the company", "Confirm with the owner, then re-share after the move"),
    "group": ("check", "Group accepts outside mail", "Allow external senders on the new group"),
}


def _file_rule(item: dict) -> str:
    if item["kind"] != "file":
        return item["kind"]
    return "longpath" if len(item["name"]) > PATH_LIMIT else "badname" if BAD_CHARS.search(item["name"]) else ""


def findings(fixed: set[str]) -> list[dict]:
    raw = []
    for p in PEOPLE:
        if p.status == "left":
            continue
        if not p.mfa:
            raw.append((f"mfa-{p.id}", "mfa", p.id, p.email))
        if p.mail_gb > MAILBOX_LIMIT_GB:
            raw.append((f"mailbox-{p.id}", "mailbox", p.id, f"{p.mail_gb} GB of mail"))
    raw += [(i["id"], _file_rule(i), i["owner"], i["name"]) for i in ITEMS if _file_rule(i)]
    out = []
    for fid, rule, owner, detail in raw:
        level, problem, fix = RULES[rule]
        out.append({"id": fid, "rule": rule, "level": level, "owner": owner, "person": BY_ID[owner].name,
                    "problem": problem, "detail": detail, "fix": fix, "fixed": fid in fixed})
    return sorted(out, key=lambda f: (f["fixed"], f["level"] != "blocks", f["person"]))


def movers() -> list[Person]:
    return [p for p in PEOPLE if p.status != "left"]


def _units(people: list[Person]) -> list[list[Person]]:
    """A delegate and the person they manage calendars for move on the same night."""
    units = {p.id: [p] for p in people if not p.delegate_of}
    for p in people:
        if p.delegate_of:
            units.setdefault(p.delegate_of, []).append(p)
    return list(units.values())


def waves(fixed: set[str], size: int, night_gb: int) -> dict:
    blocked = {f["owner"] for f in findings(fixed) if f["level"] == "blocks" and not f["fixed"]}
    held, ready = [], []
    for unit in _units(movers()):
        (held if any(p.id in blocked for p in unit) else ready).append(unit)
    order = ["IT", *[r for r in ROLE_GROUPS if r != "IT"]]
    ready.sort(key=lambda u: (order.index(u[0].role), u[0].id))

    out: list[list[list[Person]]] = []
    for unit in ready:
        gb = sum(p.mail_gb + p.drive_gb for p in unit)
        last = out[-1] if out else None
        pilot_full = len(out) == 1 and unit[0].role != "IT"
        if (
            last is None
            or pilot_full
            or sum(map(len, last)) + len(unit) > size
            or sum(p.mail_gb + p.drive_gb for u in last for p in u) + gb > night_gb
        ):
            out.append([unit])
        else:
            last.append(unit)

    rows = []
    for n, wave in enumerate(out):
        people = [p for u in wave for p in u]
        gb = sum(p.mail_gb + p.drive_gb for p in people)
        rows.append({
            "name": "Pilot" if n == 0 else f"Wave {n}",
            "night": MOVE_NIGHTS[n] if n < len(MOVE_NIGHTS) else "not yet booked",
            "people": [{"id": p.id, "name": p.name, "role": p.role} for p in people],
            "gb": gb,
            "over": gb > night_gb,
        })
    return {"waves": rows, "held": [{"id": p.id, "name": p.name} for u in held for p in u]}


# What the copy tool left behind on the pilot night: (mail, events, files, shares).
GAPS = {"arivera": (212, 0, 0, 0), "bchen": (0, 3, 0, 1)}


def reconcile(wave_one: list[dict], delta: set[str]) -> list[dict]:
    rows = []
    for ref in wave_one:
        p = BY_ID[ref["id"]]
        mail, events, files, shares = GAPS.get(p.id, (0, 0, 0, 0))
        if p.id in delta:
            mail = files = 0
        counts = {
            "mail": (p.mail_items, p.mail_items - mail),
            "events": (p.events, p.events - events),
            "files": (p.files, p.files - files),
            "shares": (p.files // 100, p.files // 100 - shares),
        }
        short = [k for k, (src, dst) in counts.items() if src != dst]
        if not short:
            next_step = "Sign off"
        elif set(short) <= {"mail", "files"}:
            next_step = "Run a second copy pass"
        else:
            next_step = "Repair by hand: recurring meetings or share links"
        rows.append({"id": p.id, "name": p.name, "counts": counts, "clean": not short, "next": next_step})
    return rows


def access(removed: set[str]) -> list[dict]:
    rows = []
    for p in PEOPLE:
        want = ROLE_GROUPS[p.role]
        have = set(p.groups)
        changes = []
        if p.status == "left":
            changes = [("remove", g) for g in sorted(have)] + [("disable", "sign-in")]
        else:
            changes = [("remove", g) for g in sorted(have - want)] + [("add", g) for g in sorted(want - have)]
        for verb, what in changes:
            cid = f"{verb}-{p.id}-{what}"
            why = ("Left the company" if p.status == "left"
                   else f"Not part of the {p.role} role" if verb == "remove"
                   else "New starter, not yet granted" if p.status == "starter" else f"Missing for {p.role}")
            rows.append({"id": cid, "person": p.name, "verb": verb, "what": what, "why": why, "done": cid in removed})
    return rows


def state(fixed: set[str], size: int, night_gb: int, delta: set[str], applied: set[str]) -> dict:
    found = findings(fixed)
    plan = waves(fixed, size, night_gb)
    pilot = plan["waves"][0]["people"] if plan["waves"] else []
    changes = access(applied)
    return {
        "summary": {
            "people": len(movers()),
            "ready": len(movers()) - len(plan["held"]),
            "held": len(plan["held"]),
            "blockers": sum(1 for f in found if f["level"] == "blocks" and not f["fixed"]),
            "nights": len(plan["waves"]),
            "gb": sum(p.mail_gb + p.drive_gb for p in movers()),
            "access": sum(1 for c in changes if not c["done"]),
        },
        "findings": found,
        "plan": plan,
        "reconcile": reconcile(pilot, delta),
        "access": changes,
    }
