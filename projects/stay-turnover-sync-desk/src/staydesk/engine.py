"""Every figure is computed here; a fix runs only when its id still matches what is proposed now."""

from .sample import CHANNELS, HOMES

HOME = {h["id"]: h for h in HOMES}
SECOND_CLEANER = 60
LATE_CHECKIN_CREDIT = 25


class BadEvent(ValueError):
    pass


def check(e: dict) -> dict:
    if e["channel"] not in CHANNELS:
        raise BadEvent("channel: not one of the channels")
    if e["kind"] == "cancelled":
        return e
    home = HOME.get(e["home"])
    if not home:
        raise BadEvent("home: not one of the homes")
    if not 1 <= e["arrive"] < e["depart"] <= 30:
        raise BadEvent("depart: must be after arrive, between day 1 and day 30")
    if not 1 <= e["guests"] <= home["sleeps"]:
        raise BadEvent(f"guests: {home['name']} sleeps {home['sleeps']}")
    for field in ("arrive_time", "depart_time"):
        h, _, m = e[field].partition(":")
        if not (h.isdigit() and m.isdigit() and len(h) == 2 and len(m) == 2 and int(h) < 24 and int(m) < 60):
            raise BadEvent(f"{field}: use a time such as 16:00")
    return e


def ingest(events: list[dict]) -> tuple[dict, list[dict]]:
    """Safe against a message sent twice and against an older one arriving after a newer one."""
    seen: set[str] = set()
    latest: dict[str, dict] = {}
    log = []
    for order, e in enumerate(events):
        if e["event_id"] in seen:
            outcome = "ignored: same message sent twice"
        elif e["ref"] in latest and latest[e["ref"]]["channel"] != e["channel"]:
            raise BadEvent("ref: already used by another channel")
        elif e["ref"] in latest and e["version"] <= latest[e["ref"]]["version"]:
            outcome = "ignored: older than what the desk already has"
        else:
            first = latest[e["ref"]]["order"] if e["ref"] in latest else order
            latest[e["ref"]] = {**e, "order": first}
            outcome = "applied"
        seen.add(e["event_id"])
        log.append({"event_id": e["event_id"], "channel": e["channel"], "ref": e["ref"], "version": e["version"], "kind": e["kind"], "outcome": outcome})
    return {r: b for r, b in latest.items() if b["kind"] != "cancelled"}, log


def _hours(t: str) -> float:
    h, m = t.split(":")
    return int(h) + int(m) / 60


def _clock(hours: float) -> str:
    minutes = round(hours * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _overlap(a: dict, b: dict) -> bool:
    return a["arrive"] < b["depart"] and b["arrive"] < a["depart"]


def _id(kind: str, *bookings: dict) -> str:
    return kind + ":" + "+".join(f"{b['ref']}.{b['version']}" for b in bookings)


def _move(book: dict, books: dict) -> dict:
    nights = book["depart"] - book["arrive"]
    here = HOME[book["home"]]
    free = [h for h in HOMES if h["id"] != book["home"] and h["sleeps"] >= book["guests"]
            and not any(o["home"] == h["id"] and _overlap(o, book) for o in books.values() if o["ref"] != book["ref"])]
    if not free:
        return {"text": f"No home is free: refund {book['ref']} and offer other dates", "cost": nights * here["nightly"],
                "how": f"{nights} nights x ${here['nightly']}", "set": {"kind": "cancelled"}}
    best = min(free, key=lambda h: (max(0, h["nightly"] - here["nightly"]), h["clean_hours"], h["id"]))
    extra = max(0, best["nightly"] - here["nightly"])
    return {"text": f"Move {book['ref']} to {best['name']} at the price already paid", "cost": extra * nights,
            "how": f"{nights} nights x ${extra} difference", "set": {"home": best["id"]}}


def issues(books: dict) -> list[dict]:
    found = []
    moved: set[str] = set()
    ordered = sorted(books.values(), key=lambda b: b["order"])
    for i, later in enumerate(ordered):
        for first in ordered[:i]:
            if first["home"] == later["home"] and first["ref"] not in moved and _overlap(first, later) and later["ref"] not in moved:
                moved.add(later["ref"])
                why = (f"{first['ref']} ({first['channel']}, days {first['arrive']}-{first['depart']}) was there first; "
                       f"{later['ref']} ({later['channel']}) wants days {later['arrive']}-{later['depart']}.")
                found.append({"id": _id("double", first, later), "kind": "Double booking", "home": HOME[later["home"]]["name"], "ref": later["ref"], "why": why,
                              "fix": _move(later, books)})
    for out in ordered:
        for into in ordered:
            if out["home"] != into["home"] or out["depart"] != into["arrive"] or out["ref"] in moved or into["ref"] in moved:
                continue
            gap = _hours(into["arrive_time"]) - _hours(out["depart_time"])
            need = HOME[out["home"]]["clean_hours"] / into.get("cleaners", 1)
            if gap >= need:
                continue
            if gap >= need / 2:
                fix = {"text": "Book a second cleaner for this turnover", "cost": SECOND_CLEANER, "how": f"two cleaners need {need / 2:g} h", "set": {"cleaners": 2}}
            else:
                at = _clock(_hours(out["depart_time"]) + need)
                fix = {"text": f"Ask {into['ref']} to arrive at {at}, with a credit", "cost": LATE_CHECKIN_CREDIT, "how": f"${LATE_CHECKIN_CREDIT} goodwill credit", "set": {"arrive_time": at}}
            found.append({"id": _id("turnover", out, into), "kind": "Turnover too short", "home": HOME[out["home"]]["name"], "ref": into["ref"],
                          "why": f"Day {into['arrive']}: {out['ref']} leaves {out['depart_time']}, {into['ref']} arrives {into['arrive_time']}. Cleaning takes {need} h, the gap is {max(gap, 0):g} h.",
                          "fix": fix})
    return found


def run(events: list[dict], approved: list[str]) -> dict:
    books, log = ingest(events)
    audit = []
    for approval in approved:
        now = {i["id"]: i for i in issues(books)}
        issue = now.get(approval)
        if not issue:
            audit.append({"id": approval, "ran": False, "text": "Not run: the bookings changed since this was proposed"})
            continue
        ref, change = issue["ref"], issue["fix"]["set"]
        if change.get("kind") == "cancelled":
            del books[ref]
        else:
            books[ref] = {**books[ref], **change}
        audit.append({"id": approval, "ran": True, "text": issue["fix"]["text"], "cost": issue["fix"]["cost"]})
    open_issues = issues(books)
    blocks = sum(len(CHANNELS) - 1 for _ in books)
    shown = ("ref", "channel", "arrive", "depart", "guests")
    homes = [{**h, "bookings": sorted(({k: b[k] for k in shown} for b in books.values() if b["home"] == h["id"]), key=lambda b: b["arrive"])} for h in HOMES]
    return {
        "homes": homes,
        "issues": open_issues,
        "log": log,
        "audit": audit,
        "spent": sum(a.get("cost", 0) for a in audit),
        "stays": len(books),
        "blocks": blocks,
        "clear": not open_issues,
    }
