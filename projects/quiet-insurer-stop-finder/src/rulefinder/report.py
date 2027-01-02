"""Puts one day's result into the words the page shows. Every number and date comes from the run."""

import json
from datetime import date, timedelta
from pathlib import Path

from rulefinder import analyze, store, world

HERE = Path(__file__).parent
TODAY = "2027-01-04"
DAYS = ("2026-11-02", "2026-11-16", "2026-11-30", TODAY)
MEANING = {197: "approval before the test is missing", 4: "the code and its addition do not fit",
           50: "not seen as medically needed", 45: "cut to the agreed price"}
ACTION = {197: "get approval before every {test} from now on", 50: "send the medical records with every {test} from now on",
          4: "check how we code every {test}"}
NUMBERS = ["no", "one", "two", "three", "four", "five", "six"]


def rules():
    return json.loads((HERE / "rules.json").read_text())


def long_day(iso):
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}"


def dollars(cents):
    return f"${cents // 100:,}"


def started(first, last, day):
    if first == last:
        return f"from {long_day(day)} on"
    a, b = date.fromisoformat(first), date.fromisoformat(last)
    end = str(b.day) if a.month == b.month else long_day(last)
    return f"from a day between {long_day(first)} and {end} on"


def began(finding):
    name = world.NAMES[finding["test"]]
    head = f"{finding['insurer']} began refusing the {name}"
    if finding["by"] == "decision":
        return f"{head} in its decisions from {long_day(finding['by_day'])} on"
    return f"{head} for tests done {started(finding['first'], finding['last'], finding['since'])}"


def headline(finding):
    return f"{began(finding)}. {finding['bills']:,} bills, {dollars(finding['cents'])} waiting."


def which_day_sentence(finding):
    if finding["by"] == "test":
        return "The rule appears to go by the day of the test."
    if finding["by"] == "decision":
        return "The rule appears to go by the day the insurer decides."
    return "It cannot be told yet whether the day of the test or the day of the decision counts."


def note(finding):
    """A letter of fixed sentences. No language model writes any of it."""
    name = world.NAMES[finding["test"]]
    since = began(finding).replace("began refusing", "refuses")
    action = ACTION[finding["reason"]].format(test=name)
    return "\n\n".join([
        f"What we see: {since}. {finding['bills']:,} bills are refused and unpaid, about {dollars(finding['cents'])} "
        f"waiting. {finding['open']:,} more have no answer yet.",
        f"What we do not know: {finding['insurer']} has not told us about a rule. We read this from its answers. "
        f"{which_day_sentence(finding)}",
        f"This week: {action}. Ask for the rule and its start day in writing. Hold the refused bills together for "
        f"one joint answer instead of {finding['bills']:,} single letters.",
    ])


def weeks(db, insurer, test):
    cursor = db.execute(store.query("weeks"), {"insurer": insurer, "test": test})
    return [dict(zip(["week", "refused", "paid", "open"], row, strict=True)) for row in cursor]


def nothing_yet(db, day):
    """Names the place that looks worst in the raw answers, and says why that is not enough."""
    since = (date.fromisoformat(day) - timedelta(days=18)).isoformat()
    rows = db.execute(
        "SELECT insurer, test, SUM(test_day >= :since), SUM(test_day >= :since AND status <> 'open'), "
        "SUM(test_day >= :since AND status = 'refused'), SUM(test_day < :since AND status = 'refused') * 1.0 "
        "/ MAX(1, SUM(test_day < :since AND status <> 'open')) FROM state GROUP BY insurer, test", {"since": since}).fetchall()
    insurer, test, bills, answered, refused, _ = max(rows, key=lambda r: (r[4] - r[5] * r[3], r[0], r[1]))
    return {"insurer": insurer, "test": test, "since": since, "bills": bills, "answered": answered, "refused": refused}


def sql_for(finding, day):
    params = {"day": day, "n": rules()["n"], "insurer": finding["insurer"], "test": finding["test"],
              "since": finding["since"], "reason": finding["reason"]}
    return store.literal(store.query("state") + store.query("affected"), params)


def affected(db, finding, day):
    params = {"day": day, "n": rules()["n"], "insurer": finding["insurer"], "test": finding["test"],
              "since": finding["since"], "reason": finding["reason"]}
    rows = db.execute(store.query("state") + store.query("affected"), params).fetchall()
    return [{"bill": b, "site": site, "test_day": long_day(d), "answer": answer,
             "reason": f"{reason}, {MEANING[reason]}" if reason else "", "cents": finding["each"] if answer == "refused" else 0}
            for b, site, d, reason, _addition, answer in rows]


def small_row(item, day):
    if not item:
        return None
    name = world.NAMES[item["test"]]
    again = (date.fromisoformat(day) + timedelta(days=28)).isoformat()
    why = [f"{dollars(item['cents'])} in all"]
    why.append("this could still be chance" if not item["passed"] else
               f"not chance, but under the {dollars(analyze.LIMIT_CENTS)} where we think a letter is worth it")
    return {"line": f"Small: another insurer refused {item['k2']} of {item['n2']} bills for the {name}, "
                    f"before {item['k1']} of {item['n1']}.",
            "verdict": f"{', and '.join(why)}. Leave it; look again on {long_day(again)}.",
            "detail": f"{item['insurer']}, tests done from {long_day(item['since'])} on, reason {item['reason']}, "
                      f"“{MEANING[item['reason']]}”. Only bills old enough to count are in these numbers. "
                      f"A finding goes into the note when it is more than chance and at least "
                      f"{dollars(analyze.LIMIT_CENTS)} wait. The limit is ours, not a standard."}


def ours_row(db, faults):
    if not faults:
        return None
    fault = faults[0]
    site, reason, insurers = fault["site"], fault["reason"], fault["insurers"]
    with_addition = "SELECT DISTINCT test FROM state WHERE addition <> ''"
    first = db.execute(f"SELECT MIN(test_day) FROM state WHERE site = ? AND addition = '' AND test IN ({with_addition})",
                       (site,)).fetchone()[0]
    after = first and db.execute(
        "SELECT bill_no, test_day, test, addition FROM state WHERE site = ? AND reason = ? AND addition = '' AND test_day >= ? "
        f"AND test IN ({with_addition}) ORDER BY test_day, bill_no LIMIT 1", (site, reason, first)).fetchone()
    before = after and db.execute(
        "SELECT bill_no, test_day, test, addition FROM state WHERE site = ? AND test = ? AND test_day < ? AND addition <> '' "
        "ORDER BY test_day DESC, bill_no LIMIT 1", (site, after[2], first)).fetchone()
    if before:
        text = (f"Not the insurers. Since {long_day(first)} the site in {site} leaves a required code addition off its bills. "
                "Repair our own file.")
        examples = [{"when": when, "bill": row[0], "day": long_day(row[1]), "test": world.NAMES[row[2]],
                     "addition": row[3] or "(empty)"} for when, row in (("Before", before), ("After", after))]
    else:
        text = (f"Not the insurers until shown otherwise. Since {long_day(fault['since'])} only bills from {site} are refused "
                "for this reason. Check our own file.")
        examples = []
    return {"line": f"Ours: reason {reason}, “{MEANING[reason]}”, went up at {NUMBERS[len(insurers)]} insurers, "
                    f"and only for bills of one site.",
            "text": text, "insurers": insurers, "examples": examples}


def core(db, day):
    chosen = rules()
    out = analyze.worth_a_letter(db, day, n=chosen["n"], margin=chosen["margin"])
    finding = out["finding"]
    result = {"day": day, "day_label": long_day(day), "n": chosen["n"], "searched": out["searched"],
              "held": store.held_lines(db, day), "finding": finding, "small": small_row(out["small"], day),
              "ours": ours_row(db, out["faults"])}
    if finding:
        shown, since = finding, finding["since"]
        result |= {"headline": headline(finding), "note": note(finding), "bills": affected(db, finding, day),
                   "sql": sql_for(finding, day), "reason_line": f"{finding['reason']}: {MEANING[finding['reason']]}."}
    else:
        shown = nothing_yet(db, day)
        since = None
        result |= {"headline": f"Nothing to tell the client yet. Of {shown['bills']} bills since {long_day(shown['since'])}, "
                               f"{shown['answered']} are answered.",
                   "note": None, "bills": [], "sql": None,
                   "reason_line": f"{shown['refused']} of those answers are refusals, but refusals come back sooner than "
                                  "payments, so this could still be chance."}
    name = world.NAMES[shown["test"]]
    young = (date.fromisoformat(day) - timedelta(days=chosen["n"] + 2)).isoformat()
    result["chart"] = {"title": f"{shown['insurer']}, {name}, by week of the test", "weeks": weeks(db, shown["insurer"], shown["test"]),
                       "since": since, "young_after": young, "is_finding": bool(finding)}
    return result


def moved(results, day):
    """What waiting costs: this day beside the next one in the list (today beside the one before)."""
    i = DAYS.index(day)
    here, other_day = results[day]["finding"], DAYS[i + 1] if day != TODAY else DAYS[i - 1]
    other = results[other_day]["finding"]
    gap = abs((date.fromisoformat(other_day) - date.fromisoformat(day)).days) // 7
    span = f"{NUMBERS[gap].capitalize()} weeks"
    if not here:
        return f"{span} later, on {long_day(other_day)}: " + (
            f"{other['bills']:,} bills and {dollars(other['cents'])} waiting can be named." if other else "still nothing to name.")
    if day == TODAY:
        if not other:
            return f"{span} earlier, on {long_day(other_day)}: nothing could be named."
        here, other, lead = other, here, f"{span} earlier, on {long_day(other_day)}"
    else:
        lead = f"{span} earlier than {long_day(other_day)}"
    if not other:
        return None
    bills, cents = other["bills"] - here["bills"], other["cents"] - here["cents"]
    return (f"{lead}: {abs(bills):,} bills {'fewer' if bills >= 0 else 'more'}, "
            f"{dollars(abs(cents))} {'less' if cents >= 0 else 'more'} waiting.")


def result(db, day):
    return core(db, day)
