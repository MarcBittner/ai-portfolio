"""Layer 3: the sheet, its reports and the sentence on how long to wait.

Shared facts are made on the scout's connection whoever reads, so no table a scout may not
read can decide, move, delay or explain them. Restricted lines are added afterwards.
"""
import json
import math
from datetime import datetime, timedelta

from .store import HERE, READERS, sql

HEALTH = "Health details stay with the medical staff."
RULES = json.loads((HERE / "sources.json").read_text())
REPORTS = json.loads((HERE / "reports.json").read_text())
FACTS = {f["id"]: f for f in RULES["facts"]}
ARRIVALS = json.loads((HERE / "files" / "camera_arrivals.json").read_text())["arrived"]
PLAYER = RULES["player"]["id"]


def label(source):
    return RULES["sources"][source]["label"]


def clock(value):
    return datetime.strptime(value[-5:], "%H:%M").strftime("%I:%M %p").lstrip("0")


def when(stamp):
    """'today 11:05 AM', 'yesterday 10:10 PM' or a date, seen from the time of the sheet."""
    days = (datetime.fromisoformat(RULES["now"]).date() - datetime.fromisoformat(stamp).date()).days
    day = {0: "today", 1: "yesterday"}.get(days) or datetime.fromisoformat(stamp).strftime("%b %-d")
    return f"{day} {clock(stamp)}"


def percent(made, out_of):
    return f"{100 * made / out_of:.1f}%"


def show(fact, value, out_of=None, unit=None):
    if fact == "threes":
        return f"{value:g}%" if unit == "percent" else percent(value, out_of)
    if fact == "pay":
        return f"${value:g}M"
    if fact == "height":
        quarters = round(value * 4)
        inches, rest = divmod(quarters, 4)
        feet, inches = divmod(inches, 12)
        return f"{feet} ft {inches}{['', '¼', '½', '¾'][rest]} in"
    return f"{value:g}"


def oldest(now, max_age_hours):
    return (datetime.fromisoformat(now) - timedelta(hours=max_age_hours)).strftime("%Y-%m-%dT%H:%M")


def choose(con, fact):
    rule = FACTS[fact]
    return [dict(r) for r in con.execute(sql("choose"), {
        "player": PLAYER, "fact": fact, "asks": rule["asks"], "owner": rule["owner"],
        "oldest": oldest(RULES["now"], rule["max_age_hours"])})]


def join_and(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def reason(fact, claims, used):
    """One plain sentence, put together from the verdicts of the claims."""
    rule = FACTS[fact]
    by = {}
    for c in claims:
        by.setdefault(c["verdict"], []).append(c)
    owner = label(rule["owner"])
    if used is None:
        return f"Open: no single current entry from the {owner}. To be settled by {rule['settled_by']}."
    if "replaced" in by:
        tail = " The copy in the {} is from before it.".format(label(by["copy_of_replaced"][0]["source"])) \
            if "copy_of_replaced" in by else ""
        return f"The {owner} corrected its own entry {when(used['as_of'])}, and the correction counts.{tail}"
    if "copy" in by:
        copy = by["copy"][0]
        origin = next(c for c in claims if c["claim_id"] == copy["copy_of"])
        return (f"The {owner} is where this is decided; the {label(copy['source'])} copied the "
                f"{label(origin['source'])}, so the two count once.")
    if "other_question" in by:
        other = by["other_question"][0]
        asked, theirs = RULES["questions"][rule["asks"]], RULES["questions"][other["question"]]
        mine = asked.split(",")[0]
        return f"The sheet asks for {mine}; the {label(other['source'])} answers another question: {theirs}."
    return f"From the {owner}, which owns this fact."


def chosen_row(con, fact):
    claims = choose(con, fact)
    used = next((c for c in claims if c["used"]), None)
    rule = FACTS[fact]
    row = {"id": fact, "title": rule["title"], "state": "ok" if used else "open", "value": None, "note": "",
           "source": None, "as_of": None, "why": reason(fact, claims, used), "lines": []}
    if used:
        row.update(value=show(fact, used["value"], used["out_of"]), source=label(rule["owner"]),
                   as_of=when(used["as_of"]))
        if fact == "threes":
            row["note"] = f"{used['value']:g} of {used['out_of']:g}"
        if fact == "pay":
            bonus = con.execute(
                "SELECT value FROM claim_shared WHERE player = ? AND fact = 'pay' AND question = 'bonus_not_earned' "
                "AND source = ?", (PLAYER, rule["owner"])).fetchone()
            if bonus:
                row["note"] = f"and up to {show('pay', round(used['value'] + bonus[0], 2))} with the bonus"
        if fact == "minutes":
            row["note"] = "minutes of playing time"
        if fact == "height":
            row["note"] = "without shoes"
    return row


def distance_row(con):
    rule = FACTS["distance"]
    games = con.execute(sql("distance"), {"player": PLAYER, "owner": rule["owner"], "games": rule["games"]}).fetchall()
    missing = [g for g in games if g["value"] is None]
    row = {"id": "distance", "title": rule["title"], "state": "waits", "value": None, "note": "", "source": None,
           "as_of": None, "lines": [],
           "why": f"Waits for last night's camera file, due {clock(rule['due'])} and not here."}
    if len(games) == rule["games"] and not missing:
        row.update(state="ok", value=f"{sum(g['value'] for g in games):.2f}", note="miles in 5 games",
                   source=label(rule["owner"]), as_of=when(max(g["played"] for g in games)),
                   why="All five camera files are in.")
    return row


def status_row(con):
    rule = FACTS["status"]
    got = con.execute(sql("status"), {"player": PLAYER}).fetchone()
    row = {"id": "status", "title": rule["title"], "state": "open", "value": None, "note": "", "source": None,
           "as_of": None, "why": f"Nothing released. To be settled by {rule['settled_by']}.", "lines": []}
    if got:
        row.update(state="ok", value=got["word"], source=label(rule["owner"]), as_of=when(got["released_at"]),
                   why=f"This is the word the medical staff released {when(got['released_at'])}.")
    return row


def restricted_lines(store, reader, rows):
    lines = []
    shown = {r["id"]: r["value"] for r in rows}
    with store.reader(reader) as con:
        if "claim_limit" in READERS[reader]:
            limit = con.execute(sql("limit"), {"player": PLAYER}).fetchone()
            if limit:
                lines.append(f"From the medical staff to the coach: at most {limit['minutes']} minutes tonight.")
        if "claim_medical" in READERS[reader]:
            notes = con.execute(sql("medical"), {"player": PLAYER}).fetchall()
            lines += [f"Record, {when(n['entered'])}: {n['note']}" for n in notes]
            for n in notes:
                if n["fact"] in shown and show(n["fact"], n["value"]) != shown[n["fact"]]:
                    lines.append(f"The record has its own figure for {FACTS[n['fact']]['title'].lower()}: "
                                 f"{show(n['fact'], n['value'])}. The sheet keeps {shown[n['fact']] or 'it open'}.")
            newer = [n for n in notes if n["newer"]]
            if newer:
                lines.append(f"The note of {when(newer[-1]['entered'])} is newer than the released word. Nobody else "
                             "can see that this note exists. Release a new word if the room should know.")
            if not notes:
                lines.append("The record holds no entry.")
        else:
            lines.append(HEALTH)
    return lines


def shared_rows(store):
    with store.reader("scout") as con:
        rows = [chosen_row(con, f) for f in ("minutes", "threes", "pay", "height")]
        return rows + [distance_row(con), status_row(con)]


def fact_reads(store):
    """Which tables and columns each fact's SQL reads, noted by the authorizer as the statements run."""
    seen = {}
    for fact in [*FACTS, "limit", "record"]:
        reads = set()
        with store.reader("doctor", reads) as con:
            if fact == "distance":
                distance_row(con)
            elif fact == "status":
                status_row(con)
            elif fact == "limit":
                con.execute(sql("limit"), {"player": PLAYER}).fetchall()
            elif fact == "record":
                con.execute(sql("medical"), {"player": PLAYER}).fetchall()
            else:
                chosen_row(con, fact)
        seen[fact] = reads
    return seen


def report_inputs(reads):
    return {r["name"]: set().union(*(reads[f] for f in r["uses"])) for r in REPORTS}


def readable_reports(reads, reader):
    """A report may be read only by a reader who may read every table that went into it."""
    inputs = report_inputs(reads)
    return [r for r in REPORTS if {table for table, _ in inputs[r["name"]]} <= READERS[reader]]


def make_reports(reads, rows, reader):
    waiting = {r["id"] for r in rows if r["state"] == "waits"}
    out = []
    for r in readable_reports(reads, reader):
        late = [f for f in r["uses"] if f in waiting]
        out.append({"name": r["name"], "title": r["title"], "state": "waits" if late else "ready",
                    "says": "waits for last night's camera file" if late else "ready"})
    return out


def waiting_sentence(arrivals, deadline, rebuild, read, held):
    def minutes(hhmm):
        h, m = hhmm.split(":")
        return 60 * int(h) + int(m)

    def text(m):
        return clock(f"{m // 60:02d}:{m % 60:02d}")

    times = sorted(minutes(a) for a in arrivals)
    by = math.ceil(times[math.ceil(0.9 * len(times)) - 1] / 5) * 5
    count = sum(t <= by for t in times)
    cut = minutes(deadline) - rebuild - read
    noun = "report goes" if held == 1 else "reports go"
    first = f"In {count} of {len(times)} evenings this file was in by {text(by)}."
    then = f"At {text(cut)} the {held} {noun} out without last night, and say so."
    if by > cut:
        then = f"That is too late to rebuild them before {text(minutes(deadline))}. " + then
    return f"{first} {then}"


def make_sheet(store, reader, reads=None):
    rows = shared_rows(store)
    rows[-1]["lines"] = restricted_lines(store, reader, rows)
    reports = make_reports(reads or fact_reads(store), rows, reader)
    held = sum(r["state"] == "waits" for r in reports)
    return {
        "reader": reader,
        "rows": rows,
        "reports": reports,
        "waiting": waiting_sentence(ARRIVALS, RULES["deadline"], RULES["rebuild_minutes"], RULES["read_minutes"], held)
        if held else "",
    }


def report(store, reader, name):
    """None both for a report this reader may not read and for one that does not exist."""
    return next((r for r in make_sheet(store, reader)["reports"] if r["name"] == name), None)


def to_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
