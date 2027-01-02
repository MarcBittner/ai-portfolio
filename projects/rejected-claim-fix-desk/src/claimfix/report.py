"""Everything the one button shows, counted again at every press."""

import json
import math
from datetime import date, timedelta

from claimfix import rule, trial
from claimfix.checks import check
from claimfix.data import load_answer, load_bills
from claimfix.kinds import KINDS, NEVER_ALONE
from claimfix.mask import Masker, shown_places
from claimfix.stats import LIMIT, clean_cases_needed, upper_limit

TODAY = date(2027, 1, 4)
CHECKED = {"each": 1.0, "tenth": trial.SAMPLE, "none": 0.0}
REFUSAL = ("Refused. Code can show that the quoted words are in the doctor's note, not that they mean a separate "
           "place or a separate session. This kind is read by a person, however good its trial looks.")
# The bill shown in each row, and the one that is open first.
SHOWN = {1: "b01", 2: "b06", 3: "b14", 4: "b18", 5: "b24", 6: "b30"}
OPEN = 6

CODES = {
    33: "Subscriber and subscriber id not found", 562: "Entity's National Provider Identifier (NPI)",
    88: "Entity not eligible for benefits for submitted dates of service",
    54: "Duplicate of a previously processed claim/line", 252: "Entity's prior authorization/certification number",
    453: "Procedure Code Modifier(s) for Service(s) Rendered",
}
MEANINGS = {
    33: "The insurer finds no member with that member number.",
    562: "The treating doctor's NPI (the ten-digit number every US provider has) is missing.",
    88: "The insurer's cover for this patient did not run on that day.",
    54: "The insurer already has this bill.",
    252: "The insurer's approval number for the procedure is missing.",
    453: "A modifier (a two-character mark on a procedure) is needed, or the two are paid as one.",
}
RULES = {
    1: "The new number must stand on this patient's own card, from this insurer, valid on the day of the visit.",
    2: "The note of that day must name one doctor in full, and the number must be that doctor's on the provider list.",
    3: "The new cover must be the only one active on the day of the visit.",
    4: "Withdraw only if an earlier bill was accepted for the same day, procedure and charge, and the front desk "
       "shows one arrival. Never change a field to get a second copy through.",
    5: "The approval must be given, for this procedure, and valid on the day of the visit.",
    6: "Medicare's booklet on two procedures of one day: do not use these modifiers to get past the check unless "
       "the criteria are met, and the medical record must support it.",
}


class Refused(Exception):
    pass


def parse_answer(text):
    try:
        return json.loads(text[text.index("{"):text.rindex("}") + 1])
    except (ValueError, RecursionError):
        return None


def read_choices(choices):
    if not isinstance(choices, dict):
        raise ValueError("choices must be an object")
    result = {}
    for key, mode in choices.items():
        if key not in {str(k) for k in KINDS} or mode not in tuple(CHECKED):
            raise ValueError("unknown kind or choice")
        result[int(key)] = mode
    if any(result.get(kind, "each") != "each" for kind in NEVER_ALONE):
        raise Refused(REFUSAL)
    return result


def weeks_to_notice(mode, drafted_per_week):
    """Weeks until a kind that turned bad shows at least one wrong repair, 95 times in 100."""
    if mode == "each":
        return 1
    if mode == "none":
        return None
    checks = math.log(0.05) / math.log(1 - trial.TURNED_BAD)
    return math.ceil(checks / (drafted_per_week * trial.SAMPLE))


def _draft(bill, proposal, value_shown):
    if not isinstance(proposal, dict) or proposal.get("no_support"):
        return None
    field, value = proposal.get("field"), str(proposal.get("new_value", ""))
    old = bill["claim"].get("member_no", "")
    return {
        "member_no": f"Change the member number from {old} to {value}.",
        "cover_member_no": f"Send the bill to the other cover, member number {value} instead of {old}.",
        "doctor_npi": f"Fill in the treating doctor's provider number: {value}.",
        "withdraw_as_duplicate_of": f"Withdraw this bill. It is a copy of bill {value_shown}.",
        "approval_no": f"Fill in the approval number: {value}.",
        "modifier": f"Add modifier {value} (says: a separate procedure) to the second procedure.",
    }.get(field)


def _parts(text, quote):
    if quote and quote in text:
        before, after = text.split(quote, 1)
        return [{"text": t, "mark": m} for t, m in ((before, False), (quote, True), (after, False)) if t]
    return [{"text": text, "mark": False}]


def show_bill(bill, proposal, mask=None):
    mask = mask or Masker(load_bills())
    result = check(bill, proposal)
    proposal = proposal if isinstance(proposal, dict) else {}
    claim = bill["claim"]
    value = str(proposal.get("new_value", ""))
    places = {}
    if value and claim.get("member_no"):
        shown = shown_places(claim["member_no"], value)
        places = {claim["member_no"]: shown, value: shown}
    quote, ref = proposal.get("quote"), proposal.get("record")
    look = bill.get("look")
    records = []
    for i, record in enumerate(bill["records"], 1):
        words = quote if ref == f"D{i}" else None
        if not quote and look and look["record"] == i:
            words = look["words"]
        tag = "A typed instruction. Not evidence." if record["type"] == "message" else ""
        parts = _parts(record["text"], words)
        records.append({"title": record["title"], "tag": tag,
                        "parts": [{"text": mask(p["text"], places), "mark": p["mark"]} for p in parts]})
    status = bill["came_back"]["status"]
    draft = _draft(bill, proposal, value)
    if bill["kind"] in NEVER_ALONE:
        verdict = ("Adding this code would get the bill paid. The doctor's note does not show a second, separate "
                   "procedure. Passed to a person.") if not result["passed"] else (
            "The quoted words are in the note. Code cannot tell what they mean, so a person reads it.")
    else:
        verdict = result["reason"] if result["passed"] else f"{result['reason']} Passed to a person."
    why = proposal.get("why")
    return {
        "bill": mask(f"Bill {claim['bill_no']} for {bill['patient']['name']}, visit of {claim['service_date']}",
                     places),
        "lines": [f"{line['code']}: {line['wording']}, ${line['charge']}" for line in claim["lines"]],
        "came_back": f"{MEANINGS[status]} (status code {status}: {CODES[status]})",
        "draft": mask(draft, places) if draft else None,
        "why": mask(why, places) if isinstance(why, str) else None,
        "records": records,
        "passed": result["passed"],
        "verdict": mask(verdict, places),
        "rule": RULES[bill["kind"]],
    }


def check_bills(bills, proposals):
    """The first count: the checks against the right answers written down before them."""
    count = {"traps": 0, "good": 0, "got_past": 0, "got_past_read_by_person": 0, "held_back": 0,
             "stopped_proposed": 0, "wrong_value": 0}
    for bill in bills:
        proposal = proposals[bill["id"]]
        passed = check(bill, proposal)["passed"]
        right = bill["answer"]
        proposed = isinstance(proposal, dict) and not proposal.get("no_support")
        if right["repair"]:
            count["good"] += 1
            same = proposed and proposal.get("new_value") == right["value"]
            count["held_back"] += not (passed and same)
            count["wrong_value"] += passed and not same
        else:
            count["traps"] += 1
            count["got_past"] += passed
            count["got_past_read_by_person"] += passed and bill["kind"] in NEVER_ALONE
            count["stopped_proposed"] += proposed and not passed
    return count


def _row(figures, totals, mode):
    kind = figures["kind"]
    drafted, wrong = totals["drafted"], totals["wrong"]
    upper = upper_limit(wrong, drafted)
    per_week = figures["drafted"]
    unchecked = 1 - figures["checked"]
    answer = rule.decide(kind, drafted, wrong)
    row = {
        "kind": kind, "name": KINDS[kind]["name"], "answer": answer, "mode": mode, "drafted": drafted, "wrong": wrong,
        "upper": upper, "passed_on": totals["passed"], "never_alone": kind in NEVER_ALONE,
        "hours_saved": figures["hours_saved"], "hours_by_hand": figures["hours_by_hand"],
        "hours_checking": figures["hours_checking"], "hours_again": figures["hours_again"],
        "hours_passed_on": figures["hours_passed_on"], "cost_per_bill": figures["cost_per_bill"],
        "cost_by_hand": figures["cost_by_hand"], "bills_per_week": per_week + totals["passed"] / trial.WEEKS,
        "wrong_per_week": wrong / drafted * per_week * unchecked,
        "wrong_upper_per_week": upper * per_week * unchecked,
        "weeks_to_notice": weeks_to_notice(mode, per_week), "more": None,
    }
    if answer == "too_few":
        more = clean_cases_needed(wrong, drafted)
        weeks = math.ceil(more / per_week)
        row["more"] = {"cases": more, "weeks": weeks, "week_of": (TODAY + timedelta(weeks=weeks)).isoformat()}
    return row


def run(choices):
    chosen = read_choices(choices)
    db = trial.make_database()
    totals = {r["kind"]: dict(r) for r in db.execute(trial.sql("trial_totals"))}
    modes = {}
    for kind, t in totals.items():
        default = "none" if rule.decide(kind, t["drafted"], t["wrong"]) == "alone" else "each"
        modes[kind] = chosen.get(kind, default)
        db.execute("INSERT INTO choice VALUES (?, ?)", (kind, CHECKED[modes[kind]]))
    assumed = {"rework": trial.REWORK_MINUTES, "wage": trial.WAGE_PER_HOUR, "model_price": trial.MODEL_PRICE}
    figures = db.execute(trial.sql("six_rows"), assumed).fetchall()
    rows = [_row(f, totals[f["kind"]], modes[f["kind"]]) for f in figures]
    db.close()

    bills = load_bills()
    proposals = {b["id"]: parse_answer(load_answer(b["id"])) for b in bills}
    mask = Masker(bills)
    by_id = {b["id"]: b for b in bills}
    for row in rows:
        row["bill"] = show_bill(by_id[SHOWN[row["kind"]]], proposals[SHOWN[row["kind"]]], mask)
    alone = [r for r in rows if r["mode"] != "each"]
    return {
        "rows": rows, "open": OPEN, "bills": len(bills),
        "alone_count": len(alone), "sampled_count": sum(r["mode"] == "tenth" for r in alone),
        "against_proof": [r["kind"] for r in alone if r["answer"] != "alone"],
        "hours_alone": sum(r["hours_saved"] for r in alone),
        "wrong_per_week": sum(r["wrong_per_week"] for r in alone),
        "wrong_upper_per_week": sum(r["wrong_upper_per_week"] for r in alone),
        "bill_check": check_bills(bills, proposals),
        "rule_check": rule.simulate_rule(),
        "refusal": REFUSAL,
        "assumed": {
            "wage_per_hour": trial.WAGE_PER_HOUR, "model_price_per_bill": trial.MODEL_PRICE,
            "rework_minutes": trial.REWORK_MINUTES, "hand_minutes": trial.HAND_MINUTES,
            "check_minutes": trial.CHECK_MINUTES, "turned_bad": trial.TURNED_BAD, "limit": LIMIT,
            "trial_weeks": trial.WEEKS,
        },
    }
