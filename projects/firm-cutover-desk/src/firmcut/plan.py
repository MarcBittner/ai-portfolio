"""Schedule, data check, go/no-go gate and leader report for one firm joining a shared platform."""

from datetime import date, timedelta

START = date(2027, 4, 19)
FIRM = "Juniper Ledger CPAs (made up)"

# id, workstream, what, owner, working days, waits for
TASKS = [
    ("assess", "Assessment", "Inventory systems, licences, devices and contracts", "Integration lead", 5, ()),
    ("identity", "Identity", "Create accounts and groups, turn on multi-factor sign-in", "Local IT", 8, ("assess",)),
    ("devices", "Devices", "Enrol laptops in device management and patching", "Managed service provider", 10, ("identity",)),
    ("trial", "Data", "Trial copy of client files, then reconcile counts and access", "Managed service provider", 7, ("identity",)),
    ("apps", "Applications", "Move tax and practice software to the shared tenant", "Technology", 12, ("identity",)),
    ("payroll", "Finance and HR", "Map payroll, time and billing into the shared finance system", "Finance and HR", 9, ("assess",)),
    ("training", "Adoption", "Train partners and staff on their own daily tasks", "Operations", 4, ("apps", "devices")),
    ("rehearse", "Cutover", "Rehearse the cutover weekend and the way back", "Integration lead", 3, ("training", "trial", "payroll")),
]
SEASONS = [((1, 15), (4, 18), "spring filing season"), ((9, 1), (10, 18), "extension deadlines")]

# client folder group: files at the firm, files after the trial copy, people who must keep access, people who have it
FOLDERS = [
    {"id": "tax", "name": "Individual tax returns", "source": 18422, "target": 18422, "access": 6, "granted": 6},
    {"id": "biz", "name": "Business tax and books", "source": 9310, "target": 9173, "access": 5, "granted": 5},
    {"id": "audit", "name": "Audit work papers", "source": 4108, "target": 4108, "access": 3, "granted": 9},
    {"id": "pay", "name": "Client payroll", "source": 2275, "target": 2275, "access": 2, "granted": 2},
]

CHECKS = {
    "mfa": ("3 partners have not set up multi-factor sign-in", "Local IT", "Book 15 minutes with each partner before the weekend"),
    "way_back": ("No written way back if tax software fails on Monday", "Integration lead", "Keep the old server read-only for two weeks and write the switch-back steps"),
}


def work_day(start: date, days: int) -> date:
    """The date `days` working days after `start` (weekends skipped)."""
    d = start
    while days > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            days -= 1
    return d


def season(d: date) -> str | None:
    for a, b, name in SEASONS:
        if a <= (d.month, d.day) <= b:
            return name
    return None


def schedule(slips: dict[str, int]) -> list[dict]:
    done: dict[str, dict] = {}
    for key, stream, what, owner, days, waits in TASKS:
        start = max((done[w]["end"] for w in waits), default=START)
        slip = slips.get(key, 0)
        done[key] = {"id": key, "stream": stream, "what": what, "owner": owner, "days": days + slip,
                     "slip": slip, "waits": list(waits), "start": start, "end": work_day(start, days + slip)}
    node, path = max(done.values(), key=lambda t: t["end"]), set()
    while node:
        path.add(node["id"])
        node = max((done[w] for w in node["waits"]), key=lambda t: t["end"], default=None)
    return [{**t, "critical": t["id"] in path} for t in done.values()]


def earliest_cutover(ready: date) -> date:
    """First Friday on or after `ready` that is outside a filing season."""
    d = ready + timedelta(days=(4 - ready.weekday()) % 7)
    while season(d):
        d += timedelta(days=7)
    return d


def folders(fixed: set[str]) -> list[dict]:
    out = []
    for f in FOLDERS:
        target = f["source"] if "copy-" + f["id"] in fixed else f["target"]
        granted = f["access"] if "access-" + f["id"] in fixed else f["granted"]
        out.append({**f, "target": target, "granted": granted,
                    "missing": f["source"] - target, "extra_access": granted - f["access"]})
    return out


def state(cutover: date | None, slips: dict[str, int], fixed: set[str]) -> dict:
    tasks = schedule(slips)
    ready = max(t["end"] for t in tasks)
    first = earliest_cutover(ready)
    chosen = cutover or first
    data = folders(fixed)
    blockers = []

    def block(key, what, owner, action, fix=None):
        blockers.append({"id": key, "what": what, "owner": owner, "action": action, "fix": fix})

    if season(chosen):
        block("season", f"{chosen:%b %-d} falls in the {season(chosen)}", "Managing partner",
              f"Choose {first:%b %-d, %Y} or later", "date")
    if chosen < ready:
        late = [t["what"] for t in tasks if t["end"] > chosen]
        block("late", f"{len(late)} tasks are not finished by {chosen:%b %-d}", "Integration lead",
              f"Work ends {ready:%b %-d}; choose {first:%b %-d, %Y} or later", "date")
    if chosen.weekday() != 4:
        block("friday", f"{chosen:%b %-d} is not a Friday", "Integration lead",
              "Cut over on a Friday so the weekend absorbs problems", "date")
    for f in data:
        if f["missing"]:
            block("copy-" + f["id"], f"{f['missing']:,} files of {f['name'].lower()} did not arrive",
                  "Managed service provider", "Copy the missing files again and count both sides", "copy-" + f["id"])
        if f["extra_access"] > 0:
            block("access-" + f["id"], f"{f['extra_access']} extra people can open {f['name'].lower()}",
                  "Local IT", "Rebuild the group from the firm's own access list", "access-" + f["id"])
    for key, (what, owner, action) in CHECKS.items():
        if key not in fixed:
            block(key, what, owner, action, key)

    go = not blockers
    slipped = [t for t in tasks if t["slip"]]
    lines = [
        f"{FIRM}: {'GO' if go else 'NO-GO'} for {chosen:%A, %B %-d, %Y}.",
        f"All work finishes {ready:%B %-d}. Earliest safe cutover: {first:%B %-d, %Y}.",
        "Longest chain: " + " > ".join(t["stream"] for t in tasks if t["critical"]) + ".",
    ]
    lines += [f"Slip: {t['stream']} is {t['slip']} working days late ({t['owner']})." for t in slipped]
    lines += [f"Open: {b['what']}. {b['owner']}: {b['action']}." for b in blockers]
    lines.append("Decision needed: hold the date until every open item is closed."
                 if blockers else "Decision needed: confirm the date with the managing partner.")
    return {"firm": FIRM, "go": go, "cutover": chosen.isoformat(), "ready": ready.isoformat(),
            "earliest": first.isoformat(), "tasks": [{**t, "start": t["start"].isoformat(), "end": t["end"].isoformat()} for t in tasks], "folders": data,
            "blockers": blockers, "report": "\n".join(lines)}
