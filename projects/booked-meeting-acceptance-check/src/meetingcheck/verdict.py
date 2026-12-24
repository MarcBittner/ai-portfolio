"""Turns what the buyer said into one verdict for the booked meeting, and says what to ask next."""
from datetime import date

from .ai import confirm
from .models import Ask, Call, Fact, Review, Rule, TurnOut, Week
from .reading import CLOCK, DAY, Finding, add_months, read, turns_of

NEXT = {
    "ready": "Hand it to the account executive with the note below.",
    "callback": "Call back before the meeting and ask what is missing.",
    "later": "Take it off this week's calendar and call again on the date shown.",
    "release": "Cancel it and give the slot back.",
    "stop": "Cancel it and mark the contact as do not contact.",
}


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def last(found: list[Finding], *kinds: str) -> Finding | None:
    return next((f for f in reversed(found) if f.kind in kinds), None)


def current_pain(found: list[Finding]) -> Finding | None:
    """The first problem named since the buyer last denied having one, or that denial when nothing followed it."""
    denied = last(found, "pain_denied")
    start = found.index(denied) if denied else 0
    return next((f for f in found[start:] if f.kind == "pain"), denied)


def check(call: Call, rule: Rule) -> Review:
    turns = turns_of(call.transcript, call.rep_name)
    extra, dropped = confirm(call.ai, turns, call.call_date)
    found = sorted(read(turns, call.call_date) + extra, key=lambda f: f.turn)
    facts: list[Fact] = []
    ask: list[Ask] = []
    fixes: list[str] = []
    release: list[str] = []
    later: list[tuple[date, str]] = []

    def fact(key, label, status, text, f: Finding | None = None):
        facts.append(Fact(key=key, label=label, status=status, text=text, quote=f.quote if f else "",
                          turn=f.turn if f else None, asked=f.asked if f else None, by=f.by if f else "rules"))

    # Fit: what the buyer says about the company beats what the CRM says.
    size = last(found, "size")
    employees = size.value if size else call.employees
    if size and call.employees and abs(size.value - call.employees) > call.employees * 0.1:
        fixes.append(f"Employees: {call.employees} in the CRM, {size.value} said on the call")
    wrong = []
    if call.industry not in rule.industries:
        wrong.append(f"industry is {call.industry}")
    if call.region not in rule.regions:
        wrong.append(f"region is {call.region}")
    if employees and not rule.min_employees <= employees <= rule.max_employees:
        wrong.append(f"{employees} employees, the rule is {rule.min_employees} to {rule.max_employees}")
    if wrong:
        text = "Outside the customer profile: " + "; ".join(wrong)
        fact("fit", "Right kind of company", "against", text, size)
        release.append(text)
    elif not employees:
        fact("fit", "Right kind of company", "missing", "Company size is unknown")
        ask.append(Ask(key="fit", question="How many people work at the company in total?",
                       why="The company size is not in the CRM and was not said on the call."))
    else:
        fact("fit", "Right kind of company", "stated", f"{call.industry}, {call.region}, {employees} employees", size)

    # Pain: only the buyer's own words count.
    pain = current_pain(found)
    agreed = last(found, "pain_agreed")
    walk = "Can you walk me through how your team does this today, step by step?"
    if pain and pain.kind == "pain":
        fact("pain", "Problem in the buyer's words", "stated", "The buyer described it", pain)
    elif not rule.need_pain:
        fact("pain", "Problem in the buyer's words", "not_needed", "Not required by your rule", pain)
    elif pain:
        fact("pain", "Problem in the buyer's words", "against", "The buyer says there is no problem", pain)
        release.append("The buyer says there is no problem")
    elif agreed:
        fact("pain", "Problem in the buyer's words", "only_agreed", "The rep said it, the buyer only agreed", agreed)
        ask.append(Ask(key="pain", question=walk,
                       why="The rep named the problem and the buyer only went along. Ask openly and let them say it."))
    else:
        fact("pain", "Problem in the buyer's words", "missing", "Nobody asked, or the buyer did not say")
        ask.append(Ask(key="pain", question=walk, why="The buyer has not named a problem yet."))

    _decider(call, rule, found, fact, ask)
    contract = _blocker(rule, call, found, fact, ask, later)

    timing = last(found, "timing")
    if not rule.need_timing:
        fact("timing", "A date they need it by", "not_needed", "Not required by your rule", timing)
    elif timing:
        horizon = add_months(call.call_date, rule.max_start_months)
        if timing.value > horizon:
            again = add_months(timing.value, -rule.max_start_months)
            fact("timing", "A date they need it by", "against",
                 f"{day(timing.value)}, more than {rule.max_start_months} months away", timing)
            later.append((again, f"They want to start on {day(timing.value)}, more than {rule.max_start_months} months away"))
        else:
            fact("timing", "A date they need it by", "stated", f"By {day(timing.value)}", timing)
    elif contract and contract.value:
        fact("timing", "A date they need it by", "stated", f"Their contract ends on {day(contract.value)}", contract)
    else:
        fact("timing", "A date they need it by", "missing", "No date and no reason to act now")
        ask.append(Ask(key="timing", question="When would you want this in place, and what happens if it slips?",
                       why="Without a date this can wait forever."))

    slot = last(found, "agreed", "not_agreed")
    if slot and slot.kind == "agreed":
        fact("time", "Said yes to a day and time", "stated", "The buyer accepted a set time", slot)
    elif not rule.need_time:
        fact("time", "Said yes to a day and time", "not_needed", "Not required by your rule", slot)
    else:
        fact("time", "Said yes to a day and time", "missing",
             "The buyer did not commit" if slot else "No day and time was accepted", slot)
        fixed = bool(DAY.search(call.meeting) and CLOCK.search(call.meeting))
        ask.append(Ask(key="time", question=f"Does {call.meeting} still work for you?" if fixed
                       else "Which day and time suit you?",
                       why="The invite is out, but the buyer never said yes to it. That is how no-shows start."))

    call_me = last(found, "call_me")
    if call_me and not (slot and slot.kind == "agreed" and slot.turn > call_me.turn):
        later.append((call_me.value, f"The buyer asked for a call in {call_me.value:%B %Y}"))
    no = last(found, "not_interested")
    if no and not (slot and slot.kind == "agreed" and slot.turn > no.turn):
        release.insert(0, "The buyer said they are not interested")
    stop = last(found, "opt_out")

    again = None
    if stop:
        verdict, reason, ask = "stop", f"The buyer asked not to be contacted: \"{stop.quote}\"", []
    elif release:
        verdict, reason, ask = "release", ". ".join(release), []
    elif later:
        again, reason = max(later)
        verdict, ask = "later", []
    elif ask:
        verdict = "callback"
        what = {"fit": "company size", "pain": "the problem in the buyer's own words", "decider": "the person who decides",
                "blocker": "when the blocker ends", "timing": "a date they need it by", "time": "a yes to the time"}
        reason = "Missing: " + ", ".join(what[a.key] for a in ask)
    else:
        verdict, reason = "ready", "Every answer your rule asks for is there"
    crm = _crm(call, verdict, again, employees, found)
    return Review(id=call.id, verdict=verdict, reason=reason, next_step=NEXT[verdict], call_again=again, facts=facts,
                  ask=ask, crm_fixes=fixes, crm=crm, note=_note(call, verdict, reason, again, facts, ask, fixes),
                  turns=[TurnOut(**vars(t)) for t in turns], dropped=dropped)


def _decider(call: Call, rule: Rule, found: list[Finding], fact, ask: list[Ask]) -> None:
    label = "The person who decides is coming"
    who = last(found, "decider_self", "decider_other")
    if who and who.kind == "decider_self":
        return fact("decider", label, "stated", f"{call.contact} decides", who)
    joins = last(found, "decider_joins", "decider_absent")
    absent = bool(joins) and joins.kind == "decider_absent"
    if joins and who and not absent:
        return fact("decider", label, "stated", f"The {who.value} will join" if who.value != "someone else"
                    else "The person who decides will join", joins)
    if who and not absent and any(who.value.lower() in i.lower() for i in call.invited):
        return fact("decider", label, "stated", f"The {who.value} decides and is on the invite", who)
    if not rule.need_decider:
        return fact("decider", label, "not_needed", "Not required by your rule", who)
    if not who:
        fact("decider", label, "missing", "Nobody asked who decides")
        ask.append(Ask(key="decider", question="Who signs off on a purchase like this?",
                       why="The call does not say who decides."))
    elif who.value == "someone else":
        fact("decider", label, "missing", "Someone else decides, no name yet", who)
        ask.append(Ask(key="decider", question="Who signs off on this, and could they join our meeting?",
                       why="The contact does not decide and did not say who does."))
    elif absent:
        fact("decider", label, "missing", f"The {who.value} decides and is not coming", joins)
        ask.append(Ask(key="decider", question=f"Could we move it to a day when the {who.value} can join?",
                       why=f"The {who.value} decides. Without them the meeting has to be held twice."))
    else:
        fact("decider", label, "missing", f"The {who.value} decides and is not on the invite", who)
        ask.append(Ask(key="decider", question=f"You said the {who.value} decides. Could they join our meeting?",
                       why=f"The {who.value} decides. Without them the meeting has to be held twice."))


def _blocker(rule: Rule, call: Call, found: list[Finding], fact, ask: list[Ask], later: list) -> Finding | None:
    label = "Nothing in the way"
    contracts = [f for f in found if f.kind == "contract"]
    contract = next((f for f in reversed(contracts) if f.value), contracts[-1] if contracts else None)
    budgets = [f for f in found if f.kind == "budget"]
    budget = next((f for f in reversed(budgets) if f.value), budgets[-1] if budgets else None)
    before = len(later) + len(ask)
    if contract and not contract.value:
        fact("blocker", label, "missing", "A running contract, end date unknown", contract)
        ask.append(Ask(key="blocker", question="When does that contract end?",
                       why="They have a contract with someone else. The end date decides when a meeting makes sense."))
    elif contract:
        start = add_months(contract.value, -rule.contract_lead_months)
        if start > call.call_date:
            fact("blocker", label, "against", f"Under contract until {day(contract.value)}", contract)
            later.append((start, f"Under contract until {day(contract.value)}. "
                                 f"Your rule is to start talking {rule.contract_lead_months} months before"))
    elif budget and not budget.value:
        fact("blocker", label, "missing", "No budget, no date for the next one", budget)
        ask.append(Ask(key="blocker", question="When does the new budget open?", why="There is no money for this today."))
    if budget and budget.value and budget.value > call.call_date:
        if before == len(later) + len(ask):
            fact("blocker", label, "against", f"No budget until {day(budget.value)}", budget)
        later.append((budget.value, f"No budget until {day(budget.value)}"))
    if before == len(later) + len(ask):
        if contract:
            fact("blocker", label, "stated", f"Contract ends on {day(contract.value)}, soon enough to talk now", contract)
        else:
            fact("blocker", label, "not_heard", "No contract or budget stop was heard on the call")
    return contract


LABEL = {"ready": "Ready for the account executive", "callback": "Call back first", "later": "Too early",
         "release": "Cancel", "stop": "Do not contact"}


def _crm(call: Call, verdict: str, again: date | None, employees: int | None, found: list[Finding]) -> dict[str, str]:
    pain, who = current_pain(found), last(found, "decider_self", "decider_other")
    timing = last(found, "timing")
    contract = next((f for f in reversed(found) if f.kind == "contract" and f.value), None)
    return {"Company": call.company, "Contact": call.contact, "Meeting": call.meeting, "Status": LABEL[verdict],
            "Call again on": again.isoformat() if again else "", "Employees": str(employees or ""),
            "Problem (buyer's words)": pain.quote if pain and pain.kind == "pain" else "",
            "Decides": (call.contact if who.kind == "decider_self" else str(who.value)) if who else "",
            "Needs it by": timing.value.isoformat() if timing else "",
            "Contract ends": contract.value.isoformat() if contract else ""}


def _note(call: Call, verdict: str, reason: str, again: date | None, facts: list[Fact], ask: list[Ask],
          fixes: list[str]) -> str:
    who = f"{call.contact}, {call.title}" if call.title else call.contact
    lines = [f"{call.company}: {LABEL[verdict]}", f"{who}. Meeting: {call.meeting or 'no time set'}", f"Why: {reason}."]
    if again:
        lines.append(f"Call again from: {day(again)}")
    lines.append("")
    for f in facts:
        said = f' "{f.quote}" (line {f.turn})' if f.quote else ""
        lines.append(f"- {f.label}: {f.text}.{said}")
    if ask:
        lines += ["", "Still to ask:"] + [f"- {a.question}" for a in ask]
    if fixes:
        lines += ["", "Correct in the CRM:"] + [f"- {x}" for x in fixes]
    return "\n".join(lines)


def week(calls: list[Call], rule: Rule) -> Week:
    reviews = [check(c, rule) for c in calls]
    count = [r.verdict for r in reviews].count
    return Week(reviews=reviews, booked=len(calls), ready=count("ready"), savable=count("callback"), target=rule.target)
