"""The call on every request and pilot, and what fits in the team's hours. No model is used here."""
import hashlib
import json
from math import floor, sqrt
from statistics import fmean, variance

from .models import LogRow, Loudest, Pilot, Plan, Portfolio, Question, Request, Result, Step, Verdict

STEERING, GOVERNANCE = "IT Steering Committee", "AI Governance Committee"
PAYBACK_MONTHS = 6
HORIZON_MONTHS = 12
FOCUS_WEIGHT = 1.5
MIN_ITEMS = 20
# Two-sided 90% points of Student's t for 19 to 30 degrees of freedom, then the value for a large sample.
T90 = dict(zip(range(19, 31), (1.729, 1.725, 1.721, 1.717, 1.714, 1.711, 1.708, 1.706, 1.703, 1.701, 1.699, 1.697),
               strict=True))
QUESTIONS = {
    "volume": "How many of these do you handle in a month?",
    "minutes_now": "How many minutes does one take today, start to finish?",
    "minutes_ai": "How many minutes would a person still spend getting the AI draft?",
    "minutes_check": "How many minutes does it take to check one draft against its source?",
    "redo_share": "Out of 100 drafts, how many would have to be corrected?",
    "minutes_redo": "How many minutes does one correction take?",
    "build_hours": "How many hours would the AI team need to build and train it?",
    "run_hours": "How many hours a month would the AI team need to keep it running?",
    "data": "Does it touch member health data or anything confidential?",
    "tool": "Which tool: the general assistant, or the platform approved for protected data?",
    "goes_outside": "Does the result leave the company?",
    "fixed_rule": "Could a written rule give the right answer every time?",
    "decides_alone": "Would anything be decided about a member without a person?",
}
FACTS = list(QUESTIONS)
CLOSES = {"not_ai": "Declined", "no_saving": "Declined", "too_small": "Declined", "stop": "Retired",
          "stop_report": "Retired"}
BLOCKED = {"ask", "change_first"}


def num(x: float) -> str:
    """One decimal, halves up, as the page rounds."""
    return f"{floor(x * 10 + 0.5) / 10 + 0:.1f}".removesuffix(".0")


def mins(x: float) -> str:
    return f"{num(x)} {'minute' if num(x) == '1' else 'minutes'}"


def committees(r: Request) -> list[str]:
    strict = r.data in ("phi", "confidential") or r.goes_outside or r.decides_alone
    return [STEERING, GOVERNANCE] if strict else [STEERING]


def judge_request(r: Request) -> Verdict:
    missing = [Question(field=f, text=q) for f, q in QUESTIONS.items() if getattr(r, f) is None]
    if missing:
        n = len(missing)
        return Verdict(advice="ask", questions=missing, committees=committees(r), steps=[
            Step(ok=False, text=f"{n} {'fact is' if n == 1 else 'facts are'} missing")],
            reason=f"{n} {'fact is' if n == 1 else 'facts are'} missing, so the saving cannot be worked out yet.")

    person = r.minutes_ai + r.minutes_check + r.redo_share * r.minutes_redo
    net_min = r.minutes_now - person
    net = r.volume * net_min / 60 - r.run_hours
    bar = (r.build_hours / PAYBACK_MONTHS + r.run_hours) * 60 / r.volume if r.volume else None
    payback = r.build_hours / net if net > 0 else None
    slack = r.minutes_check + net_min - bar if bar is not None else -1
    v = Verdict(advice="go", reason="", committees=committees(r), net_minutes=round(net_min, 2),
                net_hours=round(net, 2), claimed_hours=round(r.volume * (r.minutes_now - r.minutes_ai) / 60, 2),
                bar_minutes=round(bar, 2) if bar is not None else None,
                payback_months=round(payback, 1) if payback is not None else None,
                check_must_be=round(slack, 2) if slack >= 0 else None)

    problems = []
    if r.data != "none" and r.tool == "general":
        what = "Member health data" if r.data == "phi" else "Confidential data"
        problems.append(f"{what} would go into the general assistant. Move it to the approved platform, "
                        "or take the data out.")
    if r.decides_alone:
        problems.append("It would decide about a member with nobody looking. A person has to make that decision.")
    if r.goes_outside and r.minutes_check == 0:
        problems.append("It leaves the company and nobody checks it against the source.")
    v.steps = [
        Step(ok=not (r.data != "none" and r.tool == "general"), text="Protected data stays out of the general assistant"),
        Step(ok=not r.decides_alone, text="A person decides about members"),
        Step(ok=not (r.goes_outside and r.minutes_check == 0), text="Work that leaves the company is checked"),
        Step(ok=not r.fixed_rule, text="It needs judgement, not a fixed rule"),
        Step(ok=net > 0, text="Time is left after checking, corrections and upkeep"),
        Step(ok=payback is not None and payback <= PAYBACK_MONTHS,
             text=f"The build is earned back within {PAYBACK_MONTHS} months"),
    ]
    if problems:
        v.advice, v.reason = "change_first", " ".join(problems)
    elif r.fixed_rule:
        v.advice = "not_ai"
        v.reason = ("A written rule gives the right answer every time, so a model only adds errors to check. "
                    f"Use this instead: {r.instead or 'a report, a lookup table or a small script'}.")
    elif net <= 0:
        v.advice = "no_saving"
        v.reason = (f"Drafting gets {num(r.minutes_now - r.minutes_ai)} minutes faster, but checking and corrections "
                    f"take {num(person - r.minutes_ai)}. After upkeep it "
                    + ("saves nothing." if round(net, 1) == 0 else f"costs {num(-net)} hours a month."))
    elif payback > PAYBACK_MONTHS:
        v.advice = "too_small"
        v.reason = (f"It saves {num(net)} hours a month and takes {r.build_hours} hours to build: "
                    f"{num(payback)} months to earn back, over the limit of {PAYBACK_MONTHS}.")
    else:
        v.reason = (f"{num(net)} hours a month are left after checking, corrections and upkeep. "
                    f"The {r.build_hours} build hours are earned back in {num(payback)} months.")
    return v


def minutes(rows: list[LogRow]) -> list[float]:
    return [r.draft + r.check + r.redo for r in rows]


def judge_pilot(p: Pilot) -> Verdict:
    before = [r for r in p.log if r.when == "before"]
    with_ai = [r for r in p.log if r.when == "with_ai"]
    v = Verdict(advice="measure", reason="", bar_minutes=round(p.bar_minutes, 2), n_before=len(before),
                n_ai=len(with_ai), slips_before=sum(r.slipped for r in before),
                slips_ai=sum(r.slipped for r in with_ai))
    exposed = sum(r.exposed for r in p.log)
    if before and with_ai:
        b, a = minutes(before), minutes(with_ai)
        v.before, v.saving = round(fmean(b), 1), round(fmean(b) - fmean(a), 1)
        v.draft, v.check, v.redo = (round(fmean(getattr(r, f) for r in with_ai), 1) for f in ("draft", "check", "redo"))
        v.claimed_minutes = round(fmean(b) - fmean(r.draft for r in with_ai), 1)
        v.net_hours = round(p.volume * (fmean(b) - fmean(a)) / 60, 2)
    enough = min(len(before), len(with_ai)) >= MIN_ITEMS
    worse = False
    if enough:
        half = T90.get(min(len(b), len(a)) - 1, 1.697) * sqrt(variance(b) / len(b) + variance(a) / len(a))
        diff = fmean(b) - fmean(a)
        v.low, v.high = round(diff - half, 2), round(diff + half, 2)
        worse = v.slips_ai / len(a) > v.slips_before / len(b)
    v.steps = [
        Step(ok=not exposed, text="No protected data showed up where it should not"),
        Step(ok=enough, text=f"At least {MIN_ITEMS} items timed before and with AI"),
        Step(ok=v.high >= p.bar_minutes if enough else None, text="The saving can still reach the bar"),
        Step(ok=not worse if enough else None, text="No more errors got out than before"),
        Step(ok=v.low >= p.bar_minutes if enough else None, text="Even the low reading clears the bar"),
    ]
    if exposed:
        v.advice = "stop_report"
        v.reason = (f"Protected data showed up in {exposed} logged {'item' if exposed == 1 else 'items'}. "
                    "Stop today and report the incident, whatever it saves.")
    elif not enough:
        need = [f"{MIN_ITEMS - n} more {name}" for n, name in ((len(before), "without AI"), (len(with_ai), "with AI"))
                if n < MIN_ITEMS]
        v.reason = f"Too few items to judge. Time {' and '.join(need)}."
    elif v.high < p.bar_minutes:
        v.advice = "stop"
        v.reason = (f"Drafting is {mins(v.claimed_minutes)} faster, but checking and corrections take "
                    f"{num(v.check + v.redo)}. The real saving is {mins(v.saving)}, at best {num(v.high)}. "
                    f"It needs {num(p.bar_minutes)}.")
    elif worse:
        v.advice = "adjust"
        v.reason = (f"It saves {mins(v.saving)}, but {v.slips_ai} of {len(with_ai)} items went out with an error, "
                    f"against {v.slips_before} of {len(before)} before. Fix the check before more people use it.")
    elif v.low >= p.bar_minutes:
        v.advice = "scale"
        v.reason = (f"It saves {mins(v.saving)} an item, at worst {num(v.low)}. It needs {num(p.bar_minutes)}, "
                    "and no more errors get out than before.")
    else:
        name, most = max((("drafting", v.draft), ("checking", v.check), ("corrections", v.redo)), key=lambda x: x[1])
        v.advice = "adjust"
        v.reason = (f"The saving is {mins(v.saving)}, somewhere from {num(v.low)} to {num(v.high)}. It needs "
                    f"{num(p.bar_minutes)}. Work on {name} first: it takes {mins(most)} an item.")
    return v


def fingerprint(r: Request) -> str:
    """An approval holds for these facts only."""
    facts = {f: getattr(r, f) for f in [*FACTS, "problem", "department"]}
    return hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()[:16]


def best_set(options: list[tuple[str, int, float]], room: int) -> set[str]:
    """The exact best choice for (id, hours, value) within room; fewer hours win a tie."""
    best: list[tuple[float, int, tuple[str, ...]]] = [(0, 0, ())] * (max(room, 0) + 1)
    for id_, hours, value in options:
        for h in range(len(best) - 1, hours - 1, -1):
            v, used, ids = best[h - hours]
            if (v + value, -used - hours) > (best[h][0], -best[h][1]):
                best[h] = (v + value, used + hours, (*ids, id_))
    return set(best[-1][2])


def _choose(p: Portfolio, verdicts: dict[str, Verdict], overrides: bool) -> tuple[dict[str, str], int]:
    """The call for every item and the hours used. Without overrides, the advice is followed everywhere."""
    calls, used, options = {}, 0, []
    for i in p.items:
        v = verdicts[i.id]
        call = v.advice
        weight = FOCUS_WEIGHT if p.focus and i.department == p.focus else 1
        if i.kind == "pilot":
            if v.advice == "stop" and i.keep and overrides:
                call = "kept"
            if call not in ("stop", "stop_report"):
                used += i.support_hours
            if call == "scale":
                options.append((i.id, i.rollout_hours, HORIZON_MONTHS * v.net_hours * weight - i.rollout_hours))
        elif v.advice not in BLOCKED:
            if overrides and i.force:
                call = "go" if v.advice == "go" else "forced"
                used += i.build_hours
            elif i.sent and v.advice == "go" and not is_void(i):
                used += i.build_hours
            elif v.advice == "go":
                options.append((i.id, i.build_hours, HORIZON_MONTHS * v.net_hours * weight - i.build_hours))
        calls[i.id] = call
    chosen = best_set(options, p.hours - used)
    for id_, hours, _ in options:
        if id_ in chosen:
            used += hours
        else:
            calls[id_] = "later"
    return calls, used


def _saved(calls: dict[str, str], verdicts: dict[str, Verdict]) -> float:
    return sum(verdicts[i].net_hours for i, c in calls.items() if c in ("go", "forced", "scale"))


def is_void(r: Request) -> bool:
    return any(a.facts != fingerprint(r) for a in r.approvals.values())


def _loudest(p: Portfolio, verdicts: dict[str, Verdict], room: int) -> Loudest:
    out = Loudest()
    asks = [i for i in p.items if i.kind == "request" and i.chased and i.build_hours is not None]
    for r in sorted(asks, key=lambda r: -r.chased):
        if r.build_hours > room:
            continue
        room -= r.build_hours
        out.ids.append(r.id)
        v = verdicts[r.id]
        if v.advice == "change_first":
            out.exposes.append(r.id)
        elif v.net_hours is not None:
            out.net_hours += v.net_hours
    out.net_hours = round(out.net_hours, 1)
    return out


def _result(i, call: str, v: Verdict, free: int) -> Result:
    if i.kind == "pilot":
        running = call not in ("stop", "stop_report")
        res = Result(call=call, why=v.reason, verdict=v, hours_if_yes=i.rollout_hours,
                     team_hours=(i.support_hours if running else 0) + (i.rollout_hours if call == "scale" else 0))
        if call == "kept":
            res.why = f"Kept against the advice. It holds {i.support_hours} team hours. {v.reason}"
        elif call == "later":
            res.why = f"Ready to scale, but the {i.rollout_hours} roll-out hours do not fit beside better work."
        return res
    res = Result(call=call, why=v.reason, verdict=v, hours_if_yes=i.build_hours or 0,
                 team_hours=i.build_hours if call in ("go", "forced") else 0)
    if call == "later":
        res.why = (f"Worth doing: {num(v.net_hours)} hours a month. It needs {i.build_hours} team hours and other work "
                   f"saves more with them. {max(free, 0)} are left.")
    elif call == "forced":
        res.why = f"Put in against the advice. {v.reason}"
    res.void = i.sent and is_void(i)
    res.waiting_for = [c for c in v.committees if c not in i.approvals or i.approvals[c].decision != "approved"]
    if i.sent:
        if res.void:
            res.status = "The facts changed after a decision. Send it again."
        elif back := [(c, a.note) for c, a in i.approvals.items() if a.decision == "returned"]:
            res.status = f"Returned by the {back[0][0]}: {back[0][1]}"
        elif res.waiting_for:
            res.status = f"Waiting for the {' and the '.join(res.waiting_for)}"
        else:
            res.status = "Approved. The pilot can start."
    returned = any(a.decision == "returned" for a in i.approvals.values())
    res.can_send = call in ("go", "forced") and (not i.sent or res.void or returned)
    res.can_start = i.sent and not res.void and not res.waiting_for and call in ("go", "forced")
    return res


def reply(i, r: Result) -> str:
    """The plain-language answer for the department that asked."""
    v, about = r.verdict, f"About \"{i.title}\":"
    if r.call == "ask":
        return "\n".join([about, "we want to look at this properly. Please answer these first:",
                          *(f"- {q.text}" for q in v.questions)])
    if r.call == "change_first":
        return f"{about} not in this form. {v.reason} Send it back with that changed and we will look again."
    if r.call == "not_ai":
        return f"{about} this is a real problem, and AI is the wrong tool for it. {v.reason}"
    if r.call == "no_saving":
        fix = (f"It would be worth it if checking one took {mins(v.check_must_be)} or less."
               if v.check_must_be is not None else "Shorter checking alone would not change that.")
        return f"{about} we advise against it. {v.reason} {fix}"
    if r.call == "too_small":
        return f"{about} we advise against it for now. {v.reason} If the volume grows, ask again."
    if r.call == "later":
        return f"{about} yes, but not in this cycle. {r.why} It stays on the list with its figures."
    if r.call in ("go", "forced"):
        return (f"{about} we want to pilot this. {v.reason} Before anything starts it goes to the "
                f"{' and the '.join(v.committees)}. Please do not use it on real work until they have decided.")
    if r.call == "scale":
        return f"{about} the pilot worked and we will roll it out to the whole department. {v.reason}"
    if r.call == "measure":
        return f"{about} the pilot goes on as it is. {v.reason}"
    if r.call == "adjust":
        return f"{about} the pilot goes on with a change, and nobody new joins yet. {v.reason}"
    if r.call == "kept":
        return f"{about} the pilot goes on for one more cycle by management decision. The figures say stop. {v.reason}"
    if r.call == "stop_report":
        return f"{about} please stop using it now. {v.reason}"
    return f"{about} we are ending this pilot. {v.reason} Please go back to the way you worked before."


def packet(p: Portfolio, pl: Plan) -> str:
    """What the committees read: one entry for the AI inventory per request sent."""
    data = {"none": "none", "confidential": "confidential", "phi": "member health data"}
    parts = ["# AI requests for committee decision"]
    for i in p.items:
        if i.kind != "request" or not i.sent:
            continue
        r = pl.items[i.id]
        v = r.verdict
        parts.append("\n".join([
            f"## {i.title}", f"- Department: {i.department}", f"- Problem: {i.problem or 'not stated'}",
            f"- Decides: {', '.join(v.committees)}", f"- Status: {r.status}",
            (f"- Protected data: {data.get(i.data, 'not stated')}. "
            f"Tool: {'approved platform' if i.tool == 'approved' else 'general assistant'}"),
            (f"- Leaves the company: {'yes' if i.goes_outside else 'no'}. "
            f"Checking time planned per item: {num(i.minutes_check or 0)} minutes"),
            f"- Expected saving: {num(v.net_hours or 0)} hours a month after checking, corrections and upkeep",
            (f"- Pilot measure: stop if the saving stays under {num(v.bar_minutes or 0)} minutes an item, "
            "or if more errors get out than before"),
            f"- Advice of the AI enablement team: {'against. ' if r.call == 'forced' else ''}{v.reason}"]))
    return "\n\n".join(parts) + "\n"


def plan(p: Portfolio) -> Plan:
    verdicts = {i.id: judge_pilot(i) if i.kind == "pilot" else judge_request(i) for i in p.items}
    calls, used = _choose(p, verdicts, overrides=True)
    advised, _ = _choose(p, verdicts, overrides=False)
    saved, could = _saved(calls, verdicts), _saved(advised, verdicts)
    ran = ("go", "scale", "forced")
    held = sum(i.support_hours for i in p.items if i.kind == "pilot" and advised[i.id] not in ("stop", "stop_report"))
    items = {i.id: _result(i, calls[i.id], verdicts[i.id], p.hours - used) for i in p.items}
    for i in p.items:
        items[i.id].can_close = CLOSES.get(calls[i.id], "")
        items[i.id].reply = reply(i, items[i.id])
    return Plan(
        items=items,
        hours=p.hours, used=used, free=p.hours - used, net_hours=round(saved, 1),
        freed=sum(i.support_hours for i in p.items if i.kind == "pilot" and calls[i.id] in ("stop", "stop_report")),
        loudest=_loudest(p, verdicts, p.hours - held),
        override_cost=round(could - saved, 1),
        override_loses=[i for i in advised if advised[i] in ran and calls[i] not in ran])
