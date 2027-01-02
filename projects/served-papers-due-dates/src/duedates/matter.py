"""From the papers in force and their readings to the list of dates. Nothing here keeps state: a later paper is
one more entry in the list of papers, and every earlier list can be worked out again."""

import hashlib
import json
import re
from datetime import date, datetime, timedelta

from . import checks, readings
from .counter import RULE_6, count

CORNELL = "https://www.law.cornell.edu/rules/frcp/"
HOLIDAYS = json.loads((readings.DATA / "holidays.json").read_text())
SAMPLE = json.loads((readings.DATA / "sample.json").read_text())
PLANTED = "2027-02-19"
TITLES = {
    "admissions_answer": "Answer the {n} statements",
    "expert_names": "Name the expert witnesses",
    "discovery_close": "Finish discovery (the exchange of facts before trial)",
    "pretrial_lists": "File the lists of witnesses and exhibits",
    "trial": "Trial",
}
NUMBERS = {3: "three", 14: "fourteen"}


def long_day(day: date) -> str:
    return f"{day:%A}, {day:%B} {day.day}, {day.year}"


def _holidays(court: str) -> tuple[set, set]:
    federal = {date.fromisoformat(d) for d in HOLIDAYS["federal"]}
    return federal, {date.fromisoformat(d) for d in HOLIDAYS["state"].get(court, {})}


def _closed_name(day: date, court: str) -> str:
    iso = day.isoformat()
    return HOLIDAYS["federal"].get(iso) or HOLIDAYS["state"].get(court, {}).get(iso) or f"a {day:%A}"


def _count(start: date, days: int, direction: str, court: str, three_more: bool = False):
    # Without this year's holiday list a count would be a guess.
    end = start + timedelta(days=days if direction == "forward" else -days)
    if start.year != HOLIDAYS["year"] or end.year != HOLIDAYS["year"]:
        return None
    federal, state = _holidays(court)
    got = count(start, days, direction, federal, state, three_more)
    return got if got.result.year == HOLIDAYS["year"] else None


def _how(got, court: str, start_label: str) -> list[list[str]]:
    rows = [[start_label, long_day(got.start) + " (not counted itself)"],
            ["Number of days", f"{got.days} days {'after' if got.direction == 'forward' else 'before'}"],
            ["End of the count", long_day(got.end_of_count)]]
    if got.rolled != got.end_of_count:
        closed = [_closed_name(d, court) for d in got.skipped if (d - got.rolled).days * (1 if got.direction == "forward" else -1) < 0
                  and (d - got.end_of_count).days * (1 if got.direction == "forward" else -1) >= 0]
        way = "forward" if got.direction == "forward" else "backward, the way the count runs"
        rows.append(["Weekend or holiday", f"Closed: {', '.join(closed)}. Moved {way} to {long_day(got.rolled)}"])
    else:
        rows.append(["Weekend or holiday", "No, the end is a working day"])
    if got.added:
        rows.append(["Three more days for delivery", long_day(got.added)
                     + (f", closed, so {long_day(got.result)}" if got.result != got.added else "")])
    rows.append(["Result", long_day(got.result)])
    return rows


def _service_options(service: list[dict], days: int, court: str) -> list[tuple]:
    """Every day the certificates allow. More than one means code cannot decide."""
    out = []
    for item in service:
        way, consent = checks.delivery_of(item)
        if way in ("mail", "clerk") or (way == "courier" and consent):
            extra, why = [True], None
        elif way == "hand" or (way == "email" and consent):
            extra, why = [False], None
        else:
            extra = [False, True]
            why = ("The certificate does not say how the paper was delivered. By mail it would get three more days."
                   if way is None else
                   f"Delivery by {way} needs a written agreement, and the certificate names none.")
        for three in extra:
            got = _count(date.fromisoformat(item["day"]), days, "forward", court, three)
            if got:
                out.append((got, item, why, way))
    return out


def work_out(papers: list[dict], batches: list[tuple[list[str], list[str]]], court: str = "OH", case: str = SAMPLE["case"],
             plant: bool = False) -> dict:
    """papers in the order they arrived; batches are (paper ids, recorded answers) for each reading."""
    book = {p["id"]: p for p in papers}
    order_of = {p["id"]: n for n, p in enumerate(papers)}
    service, facts, notes, failed = [], [], [], []
    for ids, answers in batches:
        seen = {i: book[i] for i in ids}
        reading, _ = checks.read(answers, seen)
        if reading is None:
            failed += ids
            continue
        for item in reading["service"]:
            fault = checks.service_fault(item, seen, case)
            if fault:
                notes.append({"paper": item["paper"], "words": item["words"], "why": fault})
            else:
                service.append(item)
        for item in reading["dates"]:
            fault = checks.date_fault(item, seen, case)
            if fault:
                notes.append({"paper": item["paper"], "words": item["words"], "why": fault})
            else:
                facts.append(dict(item, known=set(ids)))
    facts.sort(key=lambda f: order_of[f["paper"]])
    sets = {f["event"]: f for f in facts if f["effect"] == "sets"}
    agreed = [f for f in facts if f["effect"] == "agrees"]
    lines = []

    def line(event, fact, used, **got):
        n = max(len(re.findall(r"^\d+\. ", book[i]["text"], re.MULTILINE)) for i in [fact["paper"], *used])
        title = TITLES[event].format(n=NUMBERS.get(n, n)) if n else TITLES[event].replace(" {n}", "")
        row = {"event": event, "what": title, "day": None, "days": [],
               "reason": None, "sentence": {"paper": fact["paper"], "words": fact["words"]}, "how": [],
               "rule": {"name": "Rule 6", "url": RULE_6}, "stopped": None, "cost": None}
        row.update(got)
        row["status"] = "lawyer" if row["reason"] else "settled"
        own = fact.get("own_date")
        if plant and event == "admissions_answer" and fact["effect"] == "sets" and own == row["day"]:
            own, planted = PLANTED, True
        else:
            planted = False
        row["ai_date"] = own
        if row["status"] == "settled" and own and own != row["day"] and set(used) <= fact["known"]:
            row["stopped"] = {"ai": own, "rule": row["day"], "planted": planted}
        key = [event, row["day"], row["days"], row["sentence"]["words"], row["rule"]["url"], sorted(used)]
        row["fingerprint"] = hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16]
        row["papers"] = sorted(used, key=order_of.get)
        lines.append(row)
        return row

    trial = sets.get("trial")
    trial_day = date.fromisoformat(trial["day"]) if trial and trial["day"] else None
    if trial_day:
        line("trial", trial, [trial["paper"]], day=trial["day"], rule={"name": "Rule 16", "url": CORNELL + "rule_16"},
             how=[["Fixed day", "The order names the day. Nothing is counted."], ["Result", long_day(trial_day)]])
    close = sets.get("discovery_close")
    if close and close["day"]:
        line("discovery_close", close, [close["paper"]], day=close["day"],
             rule={"name": "Rule 16", "url": CORNELL + "rule_16"},
             how=[["Fixed day", "The order names the day. Nothing is counted."],
                  ["Result", long_day(date.fromisoformat(close["day"]))]])
    for event in ("expert_names", "pretrial_lists"):
        fact = sets.get(event)
        if not fact:
            continue
        rule = {"name": "Rule 26 and Rule 6", "url": CORNELL + "rule_26"}
        if fact["counting"] == "fixed":
            line(event, fact, [fact["paper"]], day=fact["day"], rule=rule, how=[["Fixed day", "Named by the order."]])
            continue
        got = trial_day and fact["direction"] == "backward" and _count(trial_day, fact["days"], "backward", court)
        if not got:
            line(event, fact, [fact["paper"]], rule=rule, reason="There is no trial day to count back from.")
            continue
        line(event, fact, [fact["paper"], trial["paper"]], day=got.result.isoformat(), rule=rule,
             how=_how(got, court, "Trial day"))

    period = sets.get("admissions_answer")
    agreement = agreed[-1] if agreed else None
    if period or agreement:
        rule = {"name": "Rule 36 and Rule 6", "url": CORNELL + "rule_36"}
        cost = "Statements not answered in time count as admitted."
        base, used, how, options, why, days = None, [], [], [], None, []
        if period and period["counting"] == "counted":
            options = _service_options(service, period["days"], court)
            days = sorted({o[0].result for o in options})
            used = [period["paper"]] + [o[1]["paper"] for o in options]
            if options:
                got, item, why, way = min(options, key=lambda o: o[0].result)
                base = got
                how = _how(got, court, "Day of service")
                how.insert(0, ["Delivered", f"{way or 'way not stated'}, says the certificate: “{item['words']}”"])
        elif period:
            days, used = [date.fromisoformat(period["day"])], [period["paper"]]
        if len(days) > 1:
            why = why or "Two certificates give different days of service."
            if len({o[1]["day"] for o in options}) > 1:
                why = "Two certificates give different days of service."
        elif days:
            why = None
        else:
            why = "No certificate of service that code can rely on."
        fact = period
        if agreement:
            fact = agreement
            used = used + [agreement["paper"]]
            rule = {"name": "Rule 29 and Rule 36", "url": CORNELL + "rule_29"}
            if agreement["day"]:
                new = date.fromisoformat(agreement["day"])
                limits = [date.fromisoformat(s["day"]) for s in (close, trial) if s and s["day"]]
                used += [s["paper"] for s in (close, trial) if s and s["paper"] in agreement["known"]]
                if limits and new >= min(limits):
                    why = ("The agreed day is not before the end of discovery, so only the judge can allow it "
                           "(Rule 29).")
                    days = sorted(set(days[:1]) | {new})
                else:
                    why, days = None, [new]
                    how = [["Agreed between the lawyers", long_day(new)],
                           ["Check", "Before the end of discovery and before trial, so no judge is needed."],
                           ["Result", long_day(new)]]
            else:
                more = agreement["days"] or checks.weeks_named(agreement["words"])
                why = "The email gives no day."
                if more and base:
                    # "Two more weeks" may run from the day that was due or from where the thirty days ended.
                    later = {_count(d, more, "forward", court) for d in (base.end_of_count, base.result)}
                    days = sorted({g.result for g in later if g})
                    why = f"The email gives {more} more days but no day, and it can be counted two ways."
                else:
                    days = []
        shown = [d.isoformat() for d in days]
        if why:
            line("admissions_answer", fact, used, days=shown[:1] + shown[1:][-1:], reason=why, how=how, rule=rule,
                 cost=cost)
        else:
            line("admissions_answer", fact, used, day=shown[0], how=how, rule=rule, cost=cost)
    have = {row["event"] for row in lines}
    for event in TITLES:
        if event not in have and any(book[i]["type"] in ("order", "requests") for i in failed):
            mine = next(i for i in failed if book[i]["type"] in ("order", "requests"))
            line(event, {"paper": mine, "words": "", "known": set()}, [mine],
                 reason="The reading of this paper failed twice. Read the paper yourself.")
    lines.sort(key=lambda r: (r["day"] or (r["days"] or ["9999"])[0], list(TITLES).index(r["event"])))
    return {"lines": lines, "notes": notes}


def sample_work(added: list[str]) -> dict:
    papers = SAMPLE["papers"] + [SAMPLE["next"][key]["paper"] for key in added]
    batches = [([p["id"] for p in SAMPLE["papers"]], readings.recorded("sample"))]
    batches += [([key], readings.recorded(key)) for key in added]
    return work_out(papers, batches, SAMPLE["court"], SAMPLE["case"], plant=True)


def lines_for(added: list[str]) -> list[dict]:
    return sample_work(added)["lines"]


def served_by_us_due(text: str, court: str = "OH") -> tuple[date, dict]:
    """The day the other side owes an answer to requests we served by an agreed email."""
    served = re.search(r"I certify that on (\w+ \d{1,2}, \d{4})", text).group(1)
    days = int(re.search(r"within (\d+) days", text).group(1))
    start = datetime.strptime(served, "%B %d, %Y").date()
    return _count(start, days, "forward", court).result, {"name": "Rule 36 and Rule 6", "url": CORNELL + "rule_36"}
