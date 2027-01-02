"""Where each promise stands, what may be said about it, and the sentence to begin with."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NUMBER_WORDS = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
]
RANK = {"open": 2, "not_tracked": 2, "no_record": 1, "syncing": 4, "kept": 5, "dropped": 6}


def day(iso, weekday=False):
    d = date.fromisoformat(iso) if isinstance(iso, str) else iso
    return f"{d:%A, %B} {d.day}" if weekday else f"{d:%B} {d.day}"


def clock(moment):
    return f"{moment:%A} {moment.hour % 12 or 12}:{moment:%M %p}"


def evidence(record, rows, tz):
    """The rows of the copy that belong to this promise, from the day it was first said."""
    first = date.fromisoformat(record["first_said"])
    found = [r for r in rows if r["kind"] == record["kind"] != "other" and r["happened_at"].astimezone(tz).date() >= first]
    if record["kind"] == "listing":
        names = [w for w in record["subject"].lower().split() if w not in ("the", "listing", "house", "a")]
        found = [r for r in found if not names or any(n in r["text"].lower() for n in names)]
    if record["kind"] == "contacts" and record["due"]:
        due = date.fromisoformat(record["due"])
        found = [r for r in found if r["happened_at"].astimezone(tz).date() >= due]
    return found


def place(record, rows, covered_until, time_zone, now):
    """Set state, word and note on a record. Absence counts only where the copy covers the time."""
    tz = ZoneInfo(time_zone)
    found = evidence(record, rows, tz)
    need = record["count"] if record["kind"] == "calls" else None
    covered = covered_until.astimezone(tz) if covered_until else None
    ends = clock(covered) if covered else "before anything"
    end_of_due = None
    if record["due"]:
        end_of_due = datetime.combine(date.fromisoformat(record["due"]) + timedelta(days=1), time(), tz)
    note = ""
    if record["dropped"]:
        state, word = "dropped", "Dropped by her"
    elif record["kept"]:
        state, word, note = "kept", "Kept", "She said it is done."
    elif found and (need is None or len(found) >= need) and record["due"]:
        last = found[-1]["happened_at"].astimezone(tz)
        state, word = "kept", "Kept"
        note = f"{len(found)} matching row{'s' if len(found) > 1 else ''} in the copy, the last {clock(last)}."
    elif not end_of_due:
        state, word = "open", "Open, no date said"
    elif end_of_due > now:
        state, word = "open", f"Open until {day(record['due'], weekday=True)}"
        if need:
            note = f"{len(found)} of {need} calls are in the copy, which ends {ends}."
    elif record["kind"] == "other":
        state, word = "not_tracked", f"Was due {day(record['due'])}"
        note = "The copy does not record this kind of thing, so ask."
    elif covered and covered >= end_of_due:
        state, word = "no_record", "No record of it"
        note = (
            f"The copy covers all of {day(record['due'], weekday=True)} and holds no such row. "
            "A fair question, not a finding."
        )
        if found:
            note = f"{len(found)} of {need} calls are in the copy, which covers all of {day(record['due'])}."
    else:
        state, word = "syncing", f"Still syncing: our copy ends {ends}"
        note = "Rows after that have not arrived yet. This is not the same as missing."
    record.update(state=state, word=word, note=note)
    return record


def order(records):
    """Moved first, then past due with no record, then the next one due."""

    def rank(r):
        if r["state"] == "open" and r["moved"]:
            return (0, r["due"] or "9999")
        if r["state"] == "open" and not r["due"]:
            return (3, "")
        return (RANK[r["state"]], r["due"] or "9999")

    return sorted(records, key=rank)


def _said_count(count, quote):
    words = quote.lower()
    if count is None:
        return False
    return str(count) in words or (0 <= count < len(NUMBER_WORDS) and NUMBER_WORDS[count] in words)


def opening(first_name, records):
    """Built only from records that are in the list. One still syncing is never a reason to reproach."""
    for r in order(records):
        if r["state"] == "open" and r["moved"] and r["due"]:
            last = r["history"][-1]
            later = not r["history"][-2]["due"] or r["due"] > r["history"][-2]["due"]
            verb = "asked for time until" if later else "moved the date to"
            if r["kind"] == "calls" and _said_count(last["count"], last["proofs"][-1]["quote"]):
                return (
                    f"Begin here: on {day(last['call_date'])} {first_name} {verb} {day(r['due'])} for the last "
                    f"{last['count']} calls to {r['subject'] or 'clients'}. Ask how many are done."
                )
            return (
                f"Begin here: on {day(last['call_date'])} {first_name} {verb} {day(r['due'])} for this: "
                f"{r['what']}. Ask how it stands."
            )
        if r["state"] == "no_record":
            return f"Begin here: ask about “{r['what']}”, due {day(r['due'])}. Our copy holds no record of it."
        if r["state"] in ("open", "not_tracked"):
            due = f", due {day(r['due'])}" if r["due"] else ""
            return f"Begin here: ask how “{r['what']}” stands{due}."
    return f"Begin here: nothing open is on the list. Ask {first_name} what today is for."
