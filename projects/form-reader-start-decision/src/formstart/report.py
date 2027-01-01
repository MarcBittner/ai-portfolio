"""Everything the page says, built from the figures of one run. No figure is written by hand."""

import csv
import io
import math
from datetime import date, timedelta

from formstart.data import CHECK_START, CUT, GROUPS, MONDAY, PILOT_END, STEPS, TODAY_START, Case
from formstart.km import curve
from formstart.rule import (
    BACK_LIMIT,
    DAY,
    PER_MINUTE,
    SHIP_LIMIT,
    Z90,
    measure,
    pilot_of,
    ship_observations,
    steps,
)

NAMES = {
    "covered": ("Insurance pays, no approval needed", "insurance-pays", "The insurer pays without being asked first."),
    "approval": ("Insurance must approve first", "approval", "The insurer has to say yes before anything ships."),
    "copay": ("Needs help with the copay", "copay-help", "The copay is the patient's own share of the price."),
    "free": ("Gets the medicine free, must prove income", "free-medicine",
             "No insurance covers it; proof of income comes first."),
}
STEP_NAMES = {"read": "Form read", "complete": "Papers complete", "checked": "Insurance checked",
              "decided": "Approved or aid granted", "shipped": "Shipped"}
ANSWERS = {"start": ("✓", "Start"), "hold": ("✕", "Hold"), "tell": ("?", "Too few cases to tell")}
WATCH_HOURS = 3  # a week for each started group, to check the AI's work; made up
WEEKS_PER_MONTH = 52 / 12
TODAY_WEEKS = 12


def day(d: date):
    return f"{d:%a}, {d:%b} {d.day}"


def pct(share):
    return f"{round(share * 100)}%"


def middle(days):
    return "not reached yet" if days is None else f"{days:.1f}"


def number_word(n):
    return ("no", "one", "two", "three", "four")[n]


def in_step(days):
    return "under 0.1 days" if days < 0.05 else f"{days:.1f} days"


def money(value):
    return f"${value:,.0f}"


def _headline(rows, done):
    started = [r for r in rows if r["answer"] == "start"]
    n = len(started)
    if n == len(rows):
        first = "Start Monday for all four groups."
    else:
        first = f"Start Monday for {number_word(n)} of four groups." if n else "Start Monday for no group."
    rest = []
    for r in rows:
        name = NAMES[r["group"]][1]
        if r["answer"] == "hold":
            why = ("its patients got their first shipment later" if "later" in r["worse"]
                   else "more of its cases were sent back for an error")
            rest.append(f"Hold the {name} group: {why}.")
        elif r["answer"] == "tell":
            rest.append(f"Not yet for the {name} group: too few cases to tell.")
    team = ("Both teams start: this assumes the evening team finishes its training."
            if done == "training" else "Day team only: the evening team has not finished its training.")
    return " ".join([first, *rest]), team if n else ""


def _overall(rows, today):
    """All groups together, each weighted by its share of today's cases."""
    weights = {r["group"]: sum(c.group == r["group"] for c in today) / len(today) for r in rows}
    out = {}
    for arm in ("today", "pilot"):
        out[arm] = {k: sum(weights[r["group"]] * r[arm][k] for r in rows)
                    for k in ("shipped_by_day", "sent_back", "cost")}
        out[arm]["open"] = sum(r[arm]["open"] for r in rows)
        out[arm]["cases"] = sum(r[arm]["cases"] for r in rows)
    return weights, out


def _overall_median(weights, cases_by_group):
    curves = {g: curve(ship_observations(cases)) for g, cases in cases_by_group.items()}
    for at in sorted({t for c in curves.values() for t, _, _ in c}):
        left = 0.0
        for g, c in curves.items():
            left += weights[g] * next((s for t, s, _ in reversed(c) if t <= at), 1.0)
        if left <= 0.5:
            return at
    return None


def _money(rows, today, done):
    teams = ("day", "evening") if done == "training" else ("day",)
    started = [r for r in rows if r["answer"] == "start"]
    saved, cases = 0.0, 0.0
    for r in started:
        monthly = sum(c.group == r["group"] and c.team in teams for c in today) * WEEKS_PER_MONTH / TODAY_WEEKS
        saved += (r["today"]["cost"] - r["pilot"]["cost"]) * monthly
        cases += monthly
    watch = len(started) * WATCH_HOURS * WEEKS_PER_MONTH * PER_MINUTE * 60
    return {"saved": saved - watch, "cases": cases, "watch": watch}


def _more_cases(row, pilot):
    """Cases still needed before the rule could say Start, if the new way is no worse than today."""
    today = row["today"]
    need = 0
    for share, variance, limit in ((today["shipped_by_day"], today["shipped_var"], SHIP_LIMIT),
                                   (today["sent_back"], today["sent_back_var"], BACK_LIMIT)):
        room = (limit / Z90) ** 2 - variance
        if room <= 0:
            return None
        need = max(need, math.ceil(share * (1 - share) / room))
    tried = [c for c in pilot if c.group == row["group"] and c.income_checked]
    weeks_tried = ((PILOT_END - CHECK_START).days + 1) / 7
    rate = len(tried) / weeks_tried
    more = max(0, need - len(tried))
    arrive = MONDAY + timedelta(weeks=math.ceil(more / rate))
    return {"need": need, "have": len(tried), "more": more, "rate": round(rate),
            "arrive": day(arrive), "judge": day(arrive + timedelta(days=DAY))}


def _sent_back_during(cases, step):
    """Share of all cases that were sent back while in this step."""
    before = STEPS[STEPS.index(step) - 1]
    hit = 0
    for c in cases:
        start = 0.0 if before == "received" else getattr(c, before)
        end = getattr(c, step)
        if c.sent_back is not None and start is not None and start <= c.sent_back:
            hit += end is None or c.sent_back < end
    return hit / len(cases)


def _step_row(row, today, pilot, done):
    group = row["group"]
    before = steps([c for c in today if c.group == group])
    after = steps(pilot_of(pilot, group, done))
    changes = [(b - a, name) for (name, a), (_, b) in zip(before, after, strict=True)]
    growth, grown = max(changes)
    grown = grown if growth >= 0.5 else ""
    items = [{"name": STEP_NAMES[name], "today": in_step(a), "pilot": in_step(b), "grown": name == grown}
             for (name, a), (_, b) in zip(before, after, strict=True)]
    if grown:
        a, b = dict(before)[grown], dict(after)[grown]
        was = _sent_back_during([c for c in today if c.group == group], grown)
        now = _sent_back_during(pilot_of(pilot, group, done), grown)
        text = (f"The step that grew: {STEP_NAMES[grown]}, from {a:.1f} to {b:.1f} days on average. Cases sent "
                f"back during it: {pct(was)} today, {pct(now)} in the pilot.")
        if group == "free" and grown == "decided" and done != "income":
            text += (" Why, in this made-up pilot: the AI passed forms as complete with the income page missing, "
                     "so nobody asked for it until the aid decision.")
    else:
        text = "No step grew by half a day or more."
    return {"title": f"Where the time went: {NAMES[group][0].lower()}", "steps": items, "text": text,
            "grown": STEP_NAMES.get(grown, ""),
            "note": "Average days in each step, counting up to 30 days, open cases included."}


def _open_points(rows, done, more, step_row):
    points = []
    if done != "training":
        points.append(("Evening team finishes its training. Until then its cases go on as today.",
                       "Training lead", "Fri, Jan 15"))
    else:
        points.append(("Confirm before the first case that the evening team has finished its training.",
                       "Training lead", day(MONDAY)))
    for r in rows:
        name = NAMES[r["group"]][1]
        if r["group"] == "free" and done == "income" and r["answer"] == "tell":
            points.append((f"Keep a person checking income papers in the pilot and count the {name} group again.",
                           "Operations manager", more["judge"] if more else "Fri, Feb 12"))
        elif r["answer"] == "hold":
            where = (f"why the step \u201c{step_row['grown']}\u201d grew"
                     if step_row and step_row["grown"] else "what went wrong")
            points.append((f"Find out {where} for the {name} group, fix it and count the group again.",
                           "Product manager", "Fri, Jan 15"))
        elif r["answer"] == "tell":
            points.append((f"Run the pilot longer for the {name} group.", "Operations manager", "Fri, Jan 29"))
    if any(r["answer"] == "start" for r in rows):
        points.append(("Begin the weekly watch of the started groups.", "Quality lead", "Mon, Jan 11"))
    return [{"text": t, "owner": o, "date": d} for t, o, d in points]


def _summary(rows, sentence, team, done, money_line, points):
    figures = [
        f"{NAMES[r['group']][0]}: shipped within {DAY} days {pct(r['today']['shipped_by_day'])} today, "
        f"{pct(r['pilot']['shipped_by_day'])} in the pilot; sent back {pct(r['today']['sent_back'])} and "
        f"{pct(r['pilot']['sent_back'])}. {ANSWERS[r['answer']][1]}."
        for r in rows
    ]
    held = [NAMES[r["group"]][1] for r in rows if r["answer"] != "start"]
    started = [r for r in rows if r["answer"] == "start"]
    risks = []
    for r in rows:
        name = NAMES[r["group"]][1]
        if r["answer"] == "hold":
            risks.append(f"Starting the {name} group would repeat the pilot: {pct(r['pilot']['shipped_by_day'])} "
                         f"shipped within {DAY} days instead of {pct(r['today']['shipped_by_day'])}.")
        elif r["answer"] == "tell":
            risks.append(f"Nobody knows yet whether the {name} group does worse: only {r['pilot']['watched']} of "
                         f"its cases have been watched for {DAY} days.")
    risks.append("The pilot ran with the day team only. Its figures are assumed to hold for the evening team "
                 "once trained." if done == "training" else "The evening team is not trained yet.")
    risks.append("Lower cost per case never decides a start.")
    asked = []
    if started:
        asked.append(f"Approve the Monday start for {number_word(len(started))} "
                     f"group{'s' if len(started) > 1 else ''}.")
    if held:
        asked.append(f"Agree that the {' and '.join(held)} group{'s' if len(held) > 1 else ''} "
                     f"stay{'' if len(held) > 1 else 's'} on today's way.")
    if done == "income":
        asked.append("Pay for a person to check income papers in the pilot.")
    watch = [
        f"{NAMES[r['group']][0]}: the Quality lead looks each week. Back to today's way if cases shipped within "
        f"{DAY} days fall below {pct(r['today']['shipped_by_day'] - SHIP_LIMIT)} or cases sent back rise above "
        f"{pct(r['today']['sent_back'] + BACK_LIMIT)}."
        for r in started
    ]
    return {
        "title": f"AI form reader: decision for {day(MONDAY)}",
        "sections": [
            {"head": "Decision", "lines": [x for x in (sentence, team, money_line) if x]},
            {"head": "Figures", "lines": figures},
            {"head": "Risk", "lines": risks},
            {"head": "Who does what by when",
             "lines": [f"{p['owner']}, by {p['date']}: {p['text']}" for p in points]},
            {"head": "Asked of the executives", "lines": asked},
            *([{"head": "Watched after the start", "lines": watch}] if watch else []),
        ],
        "foot": f"All figures are made up, for cases from {day(TODAY_START)} to {day(PILOT_END)}, 2026, "
                f"as of {day(CUT)}.",
    }


def count_lines(c):
    return [
        f"Tried on {c['pilots']} made-up pilots with known answers: groups started although they were harmed: "
        f"{c['harmed_started']} of {c['harmed']}. Groups held without need: {c['unharmed_held']} of "
        f"{c['unharmed']}. Too few to tell: {c['too_few']}.",
        f"The same pilots read by one overall average of shipped cases, as in an ordinary weekly report: harmed "
        f"groups started: {c['average_harmed_started']} of {c['harmed']}.",
    ]


def report(today: list[Case], pilot: list[Case], done, counted):
    rows = [measure(today, pilot, g, done) for g in GROUPS]
    weights, overall = _overall(rows, today)
    by_arm = {"today": {g: [c for c in today if c.group == g] for g in GROUPS},
              "pilot": {g: pilot_of(pilot, g, done) for g in GROUPS}}
    for arm, cases in by_arm.items():
        overall[arm]["median_days"] = _overall_median(weights, cases)

    sentence, team = _headline(rows, done)
    cash = _money(rows, today, done)
    if cash["saved"] >= 0:
        money_line = (f"About {money(cash['saved'])} a month less handling cost for the started groups, after the "
                      "work of checking the AI.")
    else:
        money_line = f"About {money(-cash['saved'])} a month more handling cost, checking the AI included."
    if not any(r["answer"] == "start" for r in rows):
        money_line = "No group starts, so no money is counted."

    tell = next((r for r in rows if r["group"] == "free" and done == "income" and r["answer"] == "tell"), None)
    more = _more_cases(tell, pilot) if tell else None
    more_text = ""
    if tell and more is None:
        more_text = "Today's cases are too few for the rule to say Start, however long the pilot runs."
    elif more:
        more_text = (f"This way was tried only in the last two pilot weeks. It needs about {more['need']:,} cases "
                     f"and has {more['have']}: {more['more']:,} more. At about {more['rate']} a week they are in by "
                     f"{more['arrive']}, and can be judged {DAY} days later, on {more['judge']}. This assumes the "
                     "new way does no worse than today.")

    # The group that does not start comes first in the step view; a Hold before a Too few.
    waiting = sorted((r for r in rows if r["answer"] != "start"), key=lambda r: r["answer"] != "hold")
    step_row = _step_row(waiting[0], today, pilot, done) if waiting else None
    points = _open_points(rows, done, more, step_row)

    def cells(figures):
        return {
            "shipped": pct(figures["shipped_by_day"]),
            "median": middle(figures["median_days"]),
            "open": f"{figures['open']:,} of {figures['cases']:,}",
            "cost": f"${figures['cost']:.2f}",
            "back": pct(figures["sent_back"]),
        }

    table = [{
        "group": NAMES[r["group"]][0], "meaning": NAMES[r["group"]][2], "sign": ANSWERS[r["answer"]][0],
        "answer": ANSWERS[r["answer"]][1], "kind": r["answer"],
        "today": cells(r["today"]), "pilot": cells(r["pilot"]),
    } for r in rows]
    return {
        "done": done,
        "sentence": sentence,
        "team": team,
        "money": money_line,
        "rows": table,
        "overall": {"group": "All groups, mixed as today's cases are", "today": cells(overall["today"]),
                    "pilot": cells(overall["pilot"])},
        "more": more_text,
        "steps": step_row,
        "points": points,
        "count": count_lines(counted),
        "summary": _summary(rows, sentence, team, done, money_line, points),
    }


def as_csv(result):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    columns = (("shipped", f"shipped within {DAY} days"), ("median", "middle days to first shipment"),
               ("open", "still open"), ("cost", "cost per case"), ("back", f"sent back by day {DAY}"))
    writer.writerow(["Group", *(f"{label}, {arm}" for _, label in columns for arm in ("today", "pilot")), "Answer"])
    for row in [*result["rows"], result["overall"]]:
        writer.writerow([row["group"], *(row[arm][key] for key, _ in columns for arm in ("today", "pilot")),
                         row.get("answer", "")])
    return "\ufeff" + out.getvalue()
