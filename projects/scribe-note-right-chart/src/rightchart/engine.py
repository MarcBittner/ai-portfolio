"""Replays a clinic's day: every scribe note is matched to a visit, sent to the EHR and compared with the clinic's own list."""
import csv
import io
import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

from .ehr import Ehr, file_message
from .hl7 import Hl7Error, Message, parse_time, split_messages

ZONES = ["America/Los_Angeles", "America/Phoenix", "America/Denver", "America/Chicago", "America/New_York", "UTC"]
CHOICES = {
    "visit_field": {
        "PV1-19": "PV1-19 (visit number)", "PID-18": "PID-18 (account number)", "SCH-1": "SCH-1 (placer appointment ID)",
        "SCH-2": "SCH-2 (filler appointment ID)", "SCH-2/PV1-19": "SCH-2, or PV1-19 for walk-ins",
    },
    "clinician_field": {"PV1-7": "PV1-7 (attending doctor)", "AIP-3": "AIP-3 (person in the slot)"},
    "no_pick": {"nearest": "File on the nearest visit", "only_one": "File only if one visit fits", "hold": "Hold every one for a person"},
    "window": {n: f"{n} minutes" for n in (15, 30, 45, 60, 90)},
    "zone": {z: z for z in ZONES},
}
LABELS = {
    "visit_field": "Visit number comes from", "clinician_field": "Clinician comes from", "no_pick": "When no patient was picked",
    "window": "Largest gap between slot and recording", "zone": "Time zone of the feed",
}
ACTIONS = {"SCH-2/PV1-19": "Use SCH-2, or PV1-19 for walk-ins", "AIP-3": "Use AIP-3, the person in the slot"}
OUTCOMES = ["right", "wrong_patient", "wrong_visit", "refused", "held", "unchecked"]
MAX_MESSAGES, MAX_NOTES, MAX_LISTED = 3000, 400, 20
BOOKED, CANCELLED = {"S12", "S13", "S14"}, {"S15", "S17", "S26"}

CANDIDATES = """SELECT key, mrn, number, start, ABS(start - :started) / 60.0 AS gap
FROM visits
WHERE clinician = :clinician AND status = 'booked'
  AND start BETWEEN :started - :window * 60 AND :started + :window * 60
  AND (:mrn = '' OR mrn = :mrn)
ORDER BY gap, key"""


class BadInput(ValueError):
    pass


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)
    visit_field: Literal["PV1-19", "PID-18", "SCH-1", "SCH-2", "SCH-2/PV1-19"]
    clinician_field: Literal["PV1-7", "AIP-3"]
    no_pick: Literal["nearest", "only_one", "hold"]
    window: int = Field(ge=1, le=240)
    zone: Literal["America/Los_Angeles", "America/Phoenix", "America/Denver", "America/Chicago", "America/New_York", "UTC"]


def _rows(text: str, name: str, needed: list[str]) -> list[tuple[int, dict]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()))
    try:
        missing = [c for c in needed if c not in (reader.fieldnames or [])]
        if missing:
            raise BadInput(f"The {name} need a first line with these columns: {', '.join(needed)}. Missing: {', '.join(missing)}.")
        return [(i, {k: (v or "").strip() for k, v in row.items() if isinstance(k, str)}) for i, row in enumerate(reader, 2)]
    except csv.Error as e:
        raise BadInput(f"The {name} could not be read as CSV: {e}.") from e


def _recordings(text: str) -> list[dict]:
    out, seen = [], set()
    for n, row in _rows(text, "recordings", ["recording_id", "clinician_id", "started_at", "minutes", "patient_mrn"]):
        where = f"Recordings, row {n}"
        if not row["recording_id"] or not row["clinician_id"]:
            raise BadInput(f"{where}: recording_id and clinician_id must be filled.")
        if row["recording_id"] in seen:
            raise BadInput(f"{where}: {row['recording_id']} appears twice.")
        seen.add(row["recording_id"])
        try:
            started = datetime.fromisoformat(row["started_at"])
            if started.tzinfo is None or not 1971 <= started.year <= 2200:
                raise ValueError
        except ValueError as e:
            raise BadInput(f"{where}: started_at needs a date, time and offset, such as 2027-01-11T17:05:00Z.") from e
        if not row["minutes"].isdecimal() or int(row["minutes"][:6]) > 600:
            raise BadInput(f"{where}: minutes must be a whole number from 0 to 600.")
        started = started.astimezone(UTC)
        out.append({"id": row["recording_id"], "clinician": row["clinician_id"], "started": started,
                    "ended": started + timedelta(minutes=int(row["minutes"])), "picked": row["patient_mrn"],
                    "signed": row.get("signed", "").lower() in ("yes", "y", "true", "1"), "note": row.get("note", "")})
    if not out:
        raise BadInput("There are no recordings to check.")
    if len(out) > MAX_NOTES:
        raise BadInput(f"Too many recordings: {len(out)}. The limit is {MAX_NOTES}.")
    return sorted(out, key=lambda r: (r["ended"], r["id"]))


def _visits(text: str) -> tuple[list[dict], dict[str, dict]]:
    if not text.strip():
        return [], {}
    visits, truth, numbers = [], {}, set()
    for n, row in _rows(text, "visits", ["visit_number", "account_number", "patient_mrn", "start", "recording_id"]):
        where = f"Visit list, row {n}"
        if not row["visit_number"] or not row["patient_mrn"]:
            raise BadInput(f"{where}: visit_number and patient_mrn must be filled.")
        if row["visit_number"] in numbers:
            raise BadInput(f"{where}: visit {row['visit_number']} appears twice.")
        numbers.add(row["visit_number"])
        try:
            start = datetime.fromisoformat(row["start"]).strftime("%Y-%m-%d %H:%M")
        except ValueError as e:
            raise BadInput(f"{where}: start needs a date and time, such as 2027-01-11T09:00.") from e
        visit = {"number": row["visit_number"], "account": row["account_number"], "mrn": row["patient_mrn"], "start": start}
        visits.append(visit)
        for rec in filter(None, (x.strip() for x in row["recording_id"].split(";"))):
            if rec in truth:
                raise BadInput(f"{where}: recording {rec} is given to two visits.")
            truth[rec] = visit
    return visits, truth


def load(feed: str, recordings: str, visits: str) -> dict:
    """Parses the three files once. Anything unreadable in the feed is listed; the other two files must be whole."""
    for name, text in (("schedule feed", feed), ("recordings", recordings), ("visit list", visits)):
        try:
            text.encode()
        except UnicodeEncodeError as e:
            raise BadInput(f"A character in the {name} is not valid text, at position {e.start + 1}.") from e
    try:
        raw = split_messages(feed)
    except Hl7Error as e:
        raise BadInput(str(e)) from e
    if len(raw) > MAX_MESSAGES:
        raise BadInput(f"Too many messages: {len(raw)}. The limit is {MAX_MESSAGES}.")
    messages, problems, names, clinicians = [], [], {}, {}
    for i, text in enumerate(raw, 1):
        try:
            m = Message(text)
        except Hl7Error as e:
            problems.append(f"Message {i} was skipped: {e}.")
            continue
        messages.append((i, m))
        names[m.mrn("PID", 3)] = ", ".join(filter(None, (m.get("PID", 5), m.get("PID", 5, 2))))
        for seg, field in (("PV1", 7), ("AIP", 3)):
            if m.get(seg, field):
                clinicians[m.get(seg, field)] = m.get(seg, field, 2)
    recs = _recordings(recordings)
    listed, truth = _visits(visits)
    return {"messages": messages, "problems": problems, "names": {k: v for k, v in names.items() if k and v},
            "clinicians": clinicians, "recordings": recs, "visits": listed, "truth": truth, "events": {}}


def _event(m: Message, zone: str) -> dict | None:
    kind, trigger = m.get("MSH", 9), m.get("MSH", 9, 2)
    numbers = {"PV1-19": m.get("PV1", 19), "PID-18": m.get("PID", 18), "SCH-1": m.get("SCH", 1), "SCH-2": m.get("SCH", 2)}
    mrn, attending, slot = m.mrn("PID", 3), m.get("PV1", 7), m.get("AIP", 3)
    if kind == "SIU" and trigger in BOOKED | CANCELLED:
        key = numbers["SCH-2"] or numbers["SCH-1"]
        if not key:
            raise Hl7Error("SCH-1 and SCH-2 are both empty")
        if trigger in CANCELLED:
            return {"do": "cancel", "key": key}
        when = m.get("SCH", 11, 4) or m.get("AIP", 6)
    elif kind == "ADT" and trigger == "A04":
        key, when = "walk-in " + (numbers["PV1-19"] or mrn), m.get("PV1", 44) or m.get("MSH", 7)
    elif kind == "ADT" and trigger == "A40":
        if not mrn or not m.mrn("MRG", 1):
            raise Hl7Error("a merge needs PID-3 and MRG-1")
        return {"do": "merge", "old": m.mrn("MRG", 1), "mrn": mrn}
    else:
        return None
    if not mrn:
        raise Hl7Error("PID-3 is empty")
    return {"do": "walk-in" if kind == "ADT" else "book", "key": key, "mrn": mrn, "start": int(parse_time(when, zone).timestamp()),
            "numbers": numbers, "PV1-7": attending, "AIP-3": slot}


def _events(day: dict, zone: str) -> dict:
    if zone not in day["events"]:
        out, problems, unused, last = [], list(day["problems"]), 0, 0
        for i, m in day["messages"]:
            try:
                if m.get("MSH", 7):
                    last = int(parse_time(m.get("MSH", 7), zone).timestamp())
                event = _event(m, zone)
            except Hl7Error as e:
                problems.append(f"Message {i} was skipped: {e}.")
                continue
            if event:
                out.append(event | {"sent": last})
            else:
                unused += 1
        out.sort(key=lambda e: e["sent"])
        day["events"][zone] = {"list": out, "problems": problems, "unused": unused}
    return day["events"][zone]


def _number(event: dict, field: str) -> str:
    if field != "SCH-2/PV1-19":
        return event["numbers"][field]
    return event["numbers"]["PV1-19" if event["do"] == "walk-in" else "SCH-2"]


class _Store:
    def __init__(self, settings: Settings):
        self.s, self.merged = settings, {}
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE visits (key TEXT PRIMARY KEY, mrn TEXT, start INTEGER, clinician TEXT, number TEXT, account TEXT, status TEXT)")
        self.db.execute("CREATE INDEX by_slot ON visits (clinician, start)")

    def current(self, mrn: str) -> str:
        seen = set()
        while mrn in self.merged and mrn not in seen:
            seen.add(mrn)
            mrn = self.merged[mrn]
        return mrn

    def apply(self, e: dict) -> None:
        if e["do"] == "cancel":
            self.db.execute("UPDATE visits SET status = 'cancelled' WHERE key = ?", (e["key"],))
        elif e["do"] == "merge":
            self.merged[e["old"]] = e["mrn"]
            self.db.execute("UPDATE visits SET mrn = ? WHERE mrn = ?", (self.current(e["mrn"]), e["old"]))
        else:
            mrn, account = self.current(e["mrn"]), e["numbers"]["PV1-19"]
            # A check-in for a booked slot is not a second visit.
            if e["do"] == "walk-in" and self.db.execute(
                    "SELECT 1 FROM visits WHERE mrn = ? AND account = ? AND status = 'booked' AND ABS(start - ?) < 43200",
                    (mrn, account, e["start"])).fetchone():
                return
            clinician = (e["AIP-3"] or e["PV1-7"]) if self.s.clinician_field == "AIP-3" else e["PV1-7"]
            self.db.execute("INSERT OR REPLACE INTO visits VALUES (?, ?, ?, ?, ?, ?, 'booked')",
                            (e["key"], mrn, e["start"], clinician, _number(e, self.s.visit_field), account))


def replay(day: dict, settings: Settings) -> dict:
    """Runs the day in time order. A note sees only the messages that had arrived when its recording ended."""
    zone = ZoneInfo(settings.zone)
    clock = lambda t: datetime.fromtimestamp(t, zone).strftime("%H:%M")  # noqa: E731
    feed = _events(day, settings.zone)
    store, hospital = _Store(settings), Ehr(day["visits"])
    waiting, taken, notes = list(reversed(feed["list"])), {}, []
    for rec in day["recordings"]:
        while waiting and waiting[-1]["sent"] <= rec["ended"].timestamp():
            store.apply(waiting.pop())
        mrn = store.current(rec["picked"]) if rec["picked"] else ""
        params = {"started": int(rec["started"].timestamp()), "clinician": rec["clinician"], "window": settings.window, "mrn": mrn}
        # Only the nearest are kept: on a crowded day the full lists of 400 notes would fill the memory.
        rows = store.db.execute(CANDIDATES, params)
        found = [dict(r) for r in rows.fetchmany(MAX_LISTED)]
        fits = len(found) + sum(1 for _ in rows)
        for f in found:
            f |= {"slot": clock(f["start"]), "gap": round(f["gap"]), "name": day["names"].get(f["mrn"], "")}
        chosen, why = _choose(found, fits, rec, mrn, settings, store)
        if chosen and chosen["key"] in taken:
            chosen, why = None, f"The {chosen['slot']} visit already has note {taken[chosen['key']]}. A second one waits for a person."
        if chosen and not chosen["number"]:
            chosen, why = None, f"The {chosen['slot']} visit has nothing in {settings.visit_field}, so the note has no address."
        note = {"id": rec["id"], "clinician": rec["clinician"], "clinician_name": day["clinicians"].get(rec["clinician"], ""),
                "started": clock(params["started"]), "ended": rec["ended"].strftime("%Y%m%d%H%M%S+0000"), "picked": rec["picked"],
                "signed": False, "found": found, "fits": fits, "params": params, "why": why, "sent": "", "ack": "", "message": "", "landed": None,
                "belongs": _named(day, day["truth"].get(rec["id"])), "outcome": "held"}
        if chosen:
            note["sent"] = chosen["number"]
            note["message"] = file_message(f"{rec['id']}-T02", rec["id"], chosen["mrn"], chosen["number"], rec["clinician"],
                                           rec["note"], note["ended"])
            code, text = hospital.receive(note["message"], rec["signed"])
            note["ack"] = f"{code} {text}"
            if code == "AA":
                taken[chosen["key"]] = rec["id"]
                note["landed"] = _named(day, hospital.docs[rec["id"]]["visit"])
                note["signed"] = rec["signed"]
            note["outcome"] = _outcome(code, note["landed"], note["belongs"])
            if note["outcome"] in ("wrong_patient", "wrong_visit"):
                at = note["landed"]
                whose = (at["name"] or f"patient {at['mrn']}") if note["outcome"] == "wrong_patient" else "the same patient"
                note["why"] += f" Sent as {note['sent']}, it landed on the {at['start']} visit of {whose}."
        notes.append(note)
    while waiting:
        store.apply(waiting.pop())
    counts = {o: sum(n["outcome"] == o for n in notes) for o in OUTCOMES}
    accepted = sum(n["ack"].startswith("AA") for n in notes)
    booked = store.db.execute("SELECT COUNT(*) FROM visits WHERE status = 'booked'").fetchone()[0]
    store.db.close()
    return {"notes": notes, "counts": counts, "total": len(notes), "accepted": accepted, "visits": booked,
            "messages": len(day["messages"]), "unused": feed["unused"], "problems": feed["problems"]}


def _named(day: dict, visit: dict | None) -> dict | None:
    return visit and visit | {"name": day["names"].get(visit["mrn"], "")}


def _outcome(code: str, landed: dict | None, belongs: dict | None) -> str:
    if code != "AA":
        return "refused"
    if not landed or not belongs:
        return "unchecked"
    if landed["number"] == belongs["number"]:
        return "right"
    return "wrong_visit" if landed["mrn"] == belongs["mrn"] else "wrong_patient"


def _choose(found: list[dict], fits: int, rec: dict, mrn: str, s: Settings, store: _Store) -> tuple[dict | None, str]:
    who = f"picked patient {rec['picked']}" + (f" (now merged into {mrn})" if mrn != rec["picked"] else "")
    if not found:
        if not store.db.execute("SELECT 1 FROM visits WHERE clinician = ? LIMIT 1", (rec["clinician"],)).fetchone():
            return None, f"No visit in the feed names {rec['clinician']} in {s.clinician_field}."
        return None, (f"The {who} has no visit with this clinician within {s.window} minutes." if mrn
                      else f"No visit of this clinician within {s.window} minutes.")
    if not mrn and s.no_pick == "hold":
        return None, "No patient was picked, and the rule is to hold every such note."
    first = found[0]
    if fits == 1:
        return first, (f"The {who} has one visit in the window." if mrn else f"No patient was picked. Only the {first['slot']} visit fits.")
    if s.no_pick == "nearest":
        return first, f"{'The ' + who if mrn else 'No patient was picked'}: {fits} visits fit, and the nearest is {first['gap']} minutes away."
    slots = ", ".join(f["slot"] for f in found[:6]) + (" and more" if fits > 6 else "")
    return None, f"{'The ' + who if mrn else 'No patient was picked'}, and {fits} visits fit: {slots}."


def evidence(day: dict, settings: Settings) -> dict:
    """What the feed itself says about the fields that could carry the visit number and the clinician."""
    booked = {e["key"]: e for e in _events(day, settings.zone)["list"] if e["do"] in ("book", "walk-in")}
    appointments = [e for e in booked.values() if e["do"] == "book"]
    known, accounts = {v["number"] for v in day["visits"]}, {v["account"] for v in day["visits"]}
    fields = []
    for name in ("PV1-19", "PID-18", "SCH-1", "SCH-2"):
        values = [e["numbers"][name] for e in appointments if e["numbers"][name]]
        shared = max(set(values), key=lambda v: (values.count(v), v), default="")
        fields.append({"field": name, "filled": len(values), "different": len(set(values)), "visits": sum(v in known for v in values),
                       "accounts": sum(v in accounts for v in values), "most": values.count(shared) if shared else 0, "shared": shared})
    differ = [e for e in appointments if e["AIP-3"] and e["AIP-3"] != e["PV1-7"]]
    only_slot = sorted({e["AIP-3"] for e in appointments if e["AIP-3"]} - {e["PV1-7"] for e in appointments})
    return {"appointments": len(appointments), "fields": fields, "differ": len(differ), "only_slot": only_slot}


FACTS = ("visit_field", "clinician_field", "zone")


def _score(r: dict, fact: bool = False) -> tuple[int, ...]:
    """Lower is better. A fact about the clinic is judged by right notes minus wrong ones: a false one that holds
    every note would otherwise look safe. A rule is judged by safety first: wrong, then refused, then held."""
    c = r["counts"]
    wrong = c["wrong_patient"] + c["wrong_visit"]
    return (wrong - c["right"], wrong) if fact else (wrong, c["refused"], c["held"])


def advise(day: dict, settings: Settings) -> dict:
    """Changes one setting at a time and replays the whole day. Facts about the clinic come before rules."""
    base = replay(day, settings)
    proof = evidence(day, settings)
    if not day["truth"]:
        return {"advice": [], "tried": [], "evidence": proof}
    before = {n["id"]: n["outcome"] for n in base["notes"]}
    bad = ("wrong_patient", "wrong_visit")
    base_wrong = _score(base)[0]
    advice, tried = [], []
    for name, options in CHOICES.items():
        rows = []
        for value, label in options.items():
            if value == getattr(settings, name):
                continue
            r = replay(day, settings.model_copy(update={name: value}))
            after = {n["id"]: n["outcome"] for n in r["notes"]}
            rows.append({"setting": name, "title": LABELS[name], "value": value, "label": label, "counts": r["counts"],
                         "score": _score(r, name in FACTS), "wrong_before": base_wrong, "wrong_after": _score(r)[0],
                         "held_before": base["counts"]["held"], "held_after": r["counts"]["held"],
                         "right_before": base["counts"]["right"], "right_after": r["counts"]["right"],
                         "fixed": sum(after[i] == "right" != before[i] for i in after),
                         "broken": sum(after[i] in bad and before[i] not in bad for i in after)})
        best = min(rows, key=lambda x: x["score"])
        better = best["score"] < _score(base, name in FACTS)
        if better and (name not in FACTS or best["right_after"] > best["right_before"]):
            action = ACTIONS.get(best["value"], best["label"] if name == "no_pick" else f"Use {best['label']}")
            advice.append(best | {"action": action, "because": _because(best, settings, base, proof)})
        tried += rows
    # A rule chosen while a fact is still wrong is tuned to the wrong day.
    facts = [a for a in advice if a["setting"] in FACTS]
    advice = sorted(facts or advice, key=lambda x: x["score"])
    return {"advice": advice, "tried": tried, "evidence": proof}


def _because(a: dict, s: Settings, base: dict, proof: dict) -> str:
    n = proof["appointments"]
    if a["setting"] == "visit_field":
        now = next((f for f in proof["fields"] if f["field"] == s.visit_field), None)
        if now and now["most"] > 1 and now["accounts"] > now["visits"]:
            return (f"{s.visit_field} holds the account number here. {now['shared']} is on {now['most']} appointments of one series, and the EHR "
                    "files such a note on the first visit of the account.")
        new = next((f for f in proof["fields"] if f["field"] == str(a["value"]).split("/")[0]), None)
        return f"{new['field']} is filled on {new['filled']} of {n} appointments, and {new['visits']} of them are visit numbers the EHR knows." if new else ""
    if a["setting"] == "clinician_field":
        only = f" {', '.join(proof['only_slot'][:3])} is named only in AIP-3." if proof["only_slot"] else ""
        return (f"PV1-7 and AIP-3 name different people on {proof['differ']} of {n} appointments. PV1-7 is the supervising doctor, "
                f"AIP-3 is who sees the patient.{only}")
    if a["setting"] == "no_pick":
        open_notes = [x for x in base["notes"] if not x["picked"]]
        many = sum(x["fits"] > 1 for x in open_notes)
        return f"On {len(open_notes)} notes nobody picked a patient. On {many} of them more than one visit fits, and the nearest slot is a guess."
    if a["setting"] == "window":
        return f"Notes are matched only to slots within {s.window} minutes. {a['label'].capitalize()} gives a better day."
    return f"With slots read as {s.zone}, recordings and visits do not line up."


def verdict(run: dict, limit: int) -> dict:
    c = run["counts"]
    wrong = c["wrong_patient"] + c["wrong_visit"]
    say = lambda n, one, many: f"1 note {one}" if n == 1 else f"{n} notes {many}"  # noqa: E731
    reasons = []
    if not run["total"]:
        reasons.append("There are no notes to judge.")
    if wrong:
        reasons.append(say(wrong, "is", "are") + " misfiled. The limit is 0.")
    if c["refused"]:
        reasons.append(say(c["refused"], "is", "are") + " refused by the EHR. The limit is 0.")
    if c["unchecked"]:
        reasons.append(say(c["unchecked"], "was", "were") + " filed, but the visit list does not say where they belong.")
    if c["held"] > limit:
        reasons.append(say(c["held"], "waits", "wait") + f" for a person. The clinic can file {limit} by hand in a day.")
    return {"go": not reasons, "reasons": reasons}
