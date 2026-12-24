"""Turns a plan into this week's decisions, the ways out of a bad one, and the check before a switch-off."""
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from itertools import combinations

from .model import KEEP_ALL, PlanError, System, Workspace, apply_patch
from .plan import Plan, make_plan, months_past, people_left
from .survivors import people, yearly_for_everyone
from .usage import RECENT_DAYS

THIS_WEEK_DAYS = 6
LOOK_AHEAD_DAYS = 28
EXPORT_MAX_AGE = 7
CONTRACTOR_STEPS = (20, 40, 80)
CONTRACTOR_MAX_WEEKS = 26


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def usd(n: float) -> str:
    return f"${n:,.0f}"


def count(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def listing(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


@dataclass
class Decision:
    kind: str
    system: str
    name: str
    verdict: str
    title: str
    why: str
    due: date | None = None
    money: int = 0
    urgent: bool = True
    ways: bool = False


@dataclass
class Way:
    key: str
    title: str
    detail: str
    patch: dict
    off: date | None = None
    money_change: int = 0
    clinic_days: int = 0
    slack_days: int | None = None
    side_effects: list[str] = field(default_factory=list)
    best: bool = False


@dataclass
class Check:
    ok: bool
    text: str
    blocking: bool = True


def why_late(ws: Workspace, plan: Plan, sid: str) -> str:
    """The chain of work that sets the off date, in one or two sentences."""
    it, s = plan.items[sid], ws.system(sid)
    names = [ws.system(i).name for i in it.waits_for]
    ahead = plan.order[:plan.order.index(sid)] if sid in plan.order else []
    hours = sum(plan.items[i].hours for i in ahead)
    text = ""
    if names:
        text = f"{listing(names)} still {'needs' if len(names) == 1 else 'need'} it, so that work goes first. "
    held = [ws.system(i).name for i in it.waits_for if plan.items[i].off == it.off]
    text += (f"The team has {f'{hours:g} h of work on ' + count(len(ahead), 'other tool') + ' first, then ' if ahead else ''}"
             f"{it.hours:g} h on this one, done on {day(it.work_done)}. ")
    wait = s.wait_days if s.status == "live" else 0
    if held and it.off > it.work_done + timedelta(wait):
        text += f"It then waits until {listing(held)} {'is' if len(held) == 1 else 'are'} off on {day(it.off)}."
    elif wait:
        text += f"With {count(wait, 'day')} of parallel running it is off on {day(it.off)}."
    else:
        text += "It can go off that day."
    return text


def work_parts(ws: Workspace, plan: Plan, s: System) -> list[str]:
    """Where the hours of one tool come from, so the reader can add them up."""
    out, waits = [], plan.items[s.id].waits_for
    if s.status == "live":
        out.append(f"{s.move_hours} h to move off it")
    left = people_left(ws, s)
    if left and ws.minutes_per_person:
        out.append(f"{round(left * ws.minutes_per_person / 60, 1):g} h for {count(left, 'person', 'people')} at "
                   f"{count(ws.minutes_per_person, 'minute')} each")
    if s.status == "live":
        out += [f"{o.repoint_hours} h to repoint {o.name}" for o in ws.systems
                if s.id in o.needs and o.status != "off" and o.id not in waits and o.repoint_hours]
    return out


def decisions(ws: Workspace, plan: Plan) -> list[Decision]:
    out = []
    for s in ws.systems:
        if s.patient_data and not s.baa and s.status != "off":
            out.append(Decision(
                "baa", s.id, s.name, "Stop or sign", f"{s.name} holds patient data without a signed BAA",
                "This cannot wait until it is switched off. Get the agreement signed, or stop putting patient data in it "
                "today.", ws.as_of))
    for sid, it in plan.items.items():
        out.append(_letter(ws, plan, ws.system(sid), it))
        if it.locked_money and ws.system(sid).status != "off":
            out.append(Decision(
                "locked", sid, ws.system(sid).name, "Too late", f"The notice date for {ws.system(sid).name} has passed",
                f"It will renew for {usd(it.locked_money)}. The next chance to leave is a letter by {day(it.notice_by)}.",
                it.notice_by, it.locked_money, urgent=False))
    for u in ws.sign_ins.unlisted if ws.sign_ins else []:
        out.append(Decision(
            "unlisted", "", u.name, "Find the owner", f"{u.name} is on neither list",
            f"{count(u.people, 'person', 'people')} at {count(len(u.clinics), 'site')} signed in to it in the last "
            "30 days. Neither list says what it costs or whether it holds patient data."))
    rank = {"gap": 0, "baa": 1, "trap": 2, "thin": 3, "send": 4, "unused": 4, "unlisted": 6}
    return sorted(out, key=lambda d: (not d.urgent, rank.get(d.kind, 5), d.due or date.max, -d.money, d.name))


def _letter(ws: Workspace, plan: Plan, s: System, it) -> Decision:
    week, ahead = ws.as_of + timedelta(THIS_WEEK_DAYS), ws.as_of + timedelta(LOOK_AHEAD_DAYS)
    due, end = it.notice_by, it.contract_end
    if it.outcome == "gap":
        return Decision(
            "gap", s.id, s.name, "Sites at risk",
            f"{count(it.clinics, 'site')} would be without {s.name} for {count(it.gap_days, 'day')}",
            f"Notice is sent and the service stops on {day(it.paid_until)}. {why_late(ws, plan, s.id)}",
            it.paid_until, ways=True)
    if s.status == "off":
        if s.notice == "sent":
            return Decision("done", s.id, s.name, "Off", f"{s.name} is off", f"The last bill is for {day(end)}.",
                            end, urgent=False)
        return Decision("unused", s.id, s.name, "Send notice", f"{s.name} is off but still under contract",
                        f"Without a letter by {day(due)} it renews on {day(end)}.", due, _term(s))
    if s.notice == "sent" and it.outcome == "ends" and it.slack_days < ws.spare_days:
        return Decision(
            "thin", s.id, s.name, "No room left",
            f"{s.name}: notice is sent and only {count(it.slack_days, 'day')} to spare",
            f"The service stops on {day(end)} at {count(it.clinics, 'site')}. {why_late(ws, plan, s.id)}", end)
    if s.notice == "sent":
        why = (f"Off on {day(it.off)}, contract ends {day(end)}: {count(it.slack_days, 'day')} to spare."
               if it.outcome == "ends" else
               f"Off on {day(it.off)}. The extension runs to {day(it.paid_until)} and costs {usd(it.money)}.")
        return Decision("sent", s.id, s.name, "Notice sent", f"Notice for {s.name} is sent", why, end, it.money, False)
    if it.outcome == "renews":
        return Decision(
            "trap", s.id, s.name, "Would renew", f"{s.name} would renew for {usd(it.money)}",
            f"Notice is due by {day(due)}. Sending it is not safe yet: the contract ends {day(end)}"
            + (f" and your rule is {count(ws.spare_days, 'day')} to spare" if it.slack_days >= 0 else "") + ". "
            f"{why_late(ws, plan, s.id)}", due, it.money, due <= ahead, ways=True)
    if it.outcome == "bridged":
        return Decision(
            "send", s.id, s.name, "Send notice", f"Send notice for {s.name} with the agreed extension",
            f"Off on {day(it.off)}. The extension to {day(it.paid_until)} costs {usd(it.money)}, "
            f"a renewal {usd(_term(s))}.", due, it.money, due <= week)
    return Decision("send", s.id, s.name, "Send notice", f"Send notice for {s.name}",
                    f"It is off on {day(it.off)} and the contract ends {day(end)}: {count(it.slack_days, 'day')} to "
                    f"spare. A renewal would cost {usd(_term(s))}.", due, _term(s), due <= week)


def _term(s: System) -> int:
    return round(s.annual_cost * s.term_months / 12)


def _effects(ws: Workspace, before: Plan, after: Plan, sid: str) -> list[str]:
    out = []
    for i, new in after.items.items():
        old = before.items.get(i)
        if i == sid or old is None:
            continue
        name = ws.system(i).name
        if new.gap_days > old.gap_days:
            out.append(f"{name}: {count(new.clinics, 'site')} without it for {count(new.gap_days, 'day')}")
        elif new.money > old.money:
            out.append(f"{name} would cost {usd(new.money - old.money)} more after its contract ends")
        elif new.money < old.money or new.gap_days < old.gap_days:
            out.append(f"{name} is off in time too" if new.outcome == "ends" else f"{name} is helped too")
    return out


def ways_out(ws: Workspace, sid: str) -> dict:
    """Every way out is applied to a copy and the whole plan is worked out again, so side effects are counted."""
    s, base = ws.system(sid), make_plan(ws)
    it = base.items.get(sid)
    if it is None:
        raise PlanError(f"{s.name} is not being retired in this plan.")
    if it.outcome == "ends":
        raise PlanError(f"{s.name} is off before its contract ends in this plan. There is nothing to get out of.")
    ways: list[Way] = []
    no: list[dict] = []

    def attempt(key: str, title: str, detail: str, patch: dict, accept=("ends", "bridged")) -> bool:
        try:
            after = make_plan(apply_patch(ws, patch))
        except PlanError:
            return False
        got = after.items[sid]
        if got.outcome not in accept or after.clinic_days > base.clinic_days:
            return False
        ways.append(Way(key, title, detail, patch, got.off, after.money - base.money, after.clinic_days,
                        got.slack_days if got.outcome == "ends" else None, _effects(ws, base, after, sid)))
        return True

    protect = list(dict.fromkeys([*ws.protect, sid]))
    if not attempt("first", "Do it before everything else", "Moves it as far forward as what needs it allows.",
                   {"set": {"protect": protect}}, ("ends",)):
        no.append({"title": "Do it before everything else",
                   "reason": "No order of work has it off in time without leaving other sites short."})
    _repoint(ws, base, sid, protect, attempt, no)
    _contractor(ws, base, sid, protect, ways, attempt, no)
    spare = ws.spare_days if s.notice == "none" else 0
    months = min(24, max(1, months_past(it.contract_end, it.off + timedelta(spare))))
    # An extension can change the order and bring the off date forward, so ask only for the months still needed.
    extended = make_plan(apply_patch(ws, {"systems": {sid: {"bridge_months": months}}})).items[sid]
    if extended.outcome == "bridged":
        months = months_past(it.contract_end, extended.paid_until)
    lead = "" if s.notice == "sent" else "Send notice now and agree "
    if not attempt("bridge", f"Pay month to month for {count(months, 'month')}",
                   f"{lead or 'Agree '}{count(months, 'month')} at the monthly price plus {ws.bridge_uplift_pct}%. "
                   "The vendor has to say yes in writing before you rely on it.",
                   {"systems": {sid: {"bridge_months": months}}}, ("bridged",)):
        no.append({"title": "Pay month to month",
                   "reason": "A renewal costs the same or less." if s.notice == "none" else
                   "Two years of extensions are not enough."})
    if s.notice == "sent":
        attempt("renew", "Take the notice back and renew", "Pays a full term. The vendor has to accept it.",
                {"systems": {sid: {"notice": "none"}}}, ("ends", "renews", "bridged"))
    else:
        ways.append(Way("renew", "Let it renew", f"Pays {usd(it.money)} and removes the rush.", {}, it.off, 0,
                        base.clinic_days))
    ways.sort(key=lambda w: (w.clinic_days, w.money_change, w.key == "contractor", w.key))
    if ways:
        ways[0].best = True
    return {"system": sid, "name": s.name, "why": why_late(ws, base, sid), "contract_end": it.contract_end,
            "off": it.off, "ways": [asdict(w) for w in ways], "unavailable": no}


def _repoint(ws: Workspace, base: Plan, sid: str, protect: list[str], attempt, no: list[dict]) -> None:
    waits = base.items[sid].waits_for
    if not waits:
        return
    groups = [g for n in range(1, len(waits) + 1) for g in combinations(waits, n)] if len(waits) <= 4 else [waits]
    best = None
    for g in groups:
        patch = {"systems": {i: {"repoint_early": True} for i in g}, "set": {"protect": protect}}
        after = make_plan(apply_patch(ws, patch))
        value = (after.clinic_days, after.money, len(g))
        if after.items[sid].outcome == "ends" and (best is None or value < best[0]):
            best = value, g, patch
    if best:
        names = listing([ws.system(i).name for i in best[1]])
        hours = sum(ws.system(i).repoint_hours for i in best[1])
        if attempt("repoint", f"Repoint {names} now",
                   f"{hours} h of extra team work so it no longer waits for {'that' if len(best[1]) == 1 else 'those'} "
                   "to be retired.", best[2], ("ends",)):
            return
    no.append({"title": "Repoint what needs it",
               "reason": "Even with everything repointed it is not off in time without leaving other sites short."})


def _contractor(ws: Workspace, base: Plan, sid: str, protect: list[str], ways, attempt, no: list[dict]) -> None:
    def patch(h: int, w: int) -> dict:
        return {"set": {"contractor_hours": h, "contractor_weeks": w, "protect": protect}}

    def works(h: int, w: int) -> bool:
        after = make_plan(apply_patch(ws, patch(h, w)))
        return after.items[sid].outcome == "ends" and after.clinic_days <= base.clinic_days

    found = []
    for h in CONTRACTOR_STEPS:
        lo, hi = max(1, ws.contractor_weeks), CONTRACTOR_MAX_WEEKS
        if h < ws.contractor_hours or lo > hi or not works(h, hi):
            continue
        while lo < hi:
            mid = (lo + hi) // 2
            lo, hi = (lo, mid) if works(h, mid) else (mid + 1, hi)
        after = make_plan(apply_patch(ws, patch(h, lo)))
        found.append((after.clinic_days, after.money, h, lo))
    if found:
        _, _, h, w = min(found)
        attempt("contractor", f"Hire {h} h a week for {count(w, 'week')}",
                f"Outside help at {usd(ws.contractor_rate)} an hour, {usd(h * w * ws.contractor_rate)} in all, "
                "in the first weeks the team works.", patch(h, w), ("ends",))
    else:
        no.append({"title": "Hire outside help",
                   "reason": f"Even {CONTRACTOR_STEPS[-1]} h a week does not have it off in time: waiting days, "
                             "not hours, are the limit."})


def switch_off_checks(ws: Workspace, plan: Plan, s: System) -> list[Check]:
    out = [Check(s.status != "live", "The move is marked as done." if s.status != "live" else
                 "The move is not marked as done.")]
    # A planned repoint is not a done one, so whatever still names it stops the switch-off.
    users = [o.name for o in ws.systems if s.id in o.needs and o.status != "off"]
    out.append(Check(not users, f"{listing(users)} still {'needs' if len(users) == 1 else 'need'} it. Repoint "
                     f"{'it' if len(users) == 1 else 'them'}, then untick this tool under \"Needs these to run\"."
                     if users else "No other tool on the list needs it."))
    out.append(_sign_in_check(ws, s))
    survivor = plan.choices[s.function.lower()].survivor
    if s.patient_data:
        out.append(_archive_check(s))
        if survivor and survivor != KEEP_ALL:
            keep = ws.system(survivor)
            if not keep.baa:
                out.append(Check(False, f"{keep.name} takes over and has no signed BAA."))
    out.append(Check(s.notice == "sent", "Notice is sent." if s.notice == "sent" else
                     "Notice is not sent: it would be off and still billed.", blocking=False))
    if s.patient_data:
        out.append(Check(False, "Afterwards: get written confirmation that the vendor returned or destroyed the "
                         "patient data.", blocking=False))
    return out


def _sign_in_check(ws: Workspace, s: System) -> Check:
    log = ws.sign_ins
    if not log or s.id not in log.systems:
        return Check(False, "No sign-in export covers it. That is not proof that nobody uses it.")
    age = (ws.as_of - log.read_for).days
    if not 0 <= age <= EXPORT_MAX_AGE:
        return Check(False, f"The sign-in export was read for {day(log.read_for)}. Load a current one.")
    u = log.systems[s.id]
    if u.recent_people:
        sites = listing(sorted({e.clinic for e in u.recent}))
        early = f", {count(u.recent_early, 'time')} before 8 a.m." if u.recent_early else ""
        return Check(False, f"{count(u.recent_people, 'person', 'people')} signed in within the last {RECENT_DAYS} "
                            f"days, most recently at {sites}{early}".rstrip(".") + ".")
    return Check(True, f"Nobody signed in within the last {RECENT_DAYS} days.")


def _archive_check(s: System) -> Check:
    if not s.records:
        return Check(False, "It holds patient data but no record count is entered.")
    if s.records_archived != s.records:
        n = abs(s.records - s.records_archived)
        return Check(False, f"{count(n, 'record')} {'missing from' if s.records_archived < s.records else 'too many in'}"
                            f" the archive: {s.records_archived:,} of {s.records:,}.")
    return Check(True, f"All {s.records:,} records are in the archive.")


def summary(ws: Workspace, plan: Plan) -> dict:
    before = sum(s.annual_cost for s in ws.systems)
    after = 0
    for c in plan.choices.values():
        group = [ws.system(i) for i in c.systems]
        if c.survivor == KEEP_ALL:
            after += sum(s.annual_cost for s in group if s.status != "off")
        elif c.survivor:
            after += yearly_for_everyone(ws, ws.system(c.survivor), group)
    live = [i for i in plan.items.values() if ws.system(i.id).status != "off"]
    return {"yearly_before": before, "yearly_after": after,
            "per_person_before": round(before / ws.headcount), "per_person_after": round(after / ws.headcount),
            "avoided": sum(_term(ws.system(i.id)) for i in plan.items.values() if i.outcome == "ends"),
            "waste": plan.money, "contractor": plan.contractor_money, "clinic_days": plan.clinic_days,
            "retiring": len(live), "last_off": max((i.off for i in live), default=None), "proven": plan.proven}


def overview(ws: Workspace) -> dict:
    plan = make_plan(ws)
    notes = [f"{ws.system(i).name} is pinned to be off before its contract ends, and no order makes it."
             for i in plan.unprotected]
    if ws.sign_ins and not 0 <= (ws.as_of - ws.sign_ins.read_for).days <= EXPORT_MAX_AGE:
        notes.append(f"The sign-in export was read for {day(ws.sign_ins.read_for)}. Load a current one.")
    rows = {}
    for sid, it in plan.items.items():
        s = ws.system(sid)
        checks = switch_off_checks(ws, plan, s) if s.status != "off" else []
        rows[sid] = asdict(it) | {"why": why_late(ws, plan, sid) if sid in plan.order else "Already off.",
                                  "work": work_parts(ws, plan, s), "checks": [asdict(c) for c in checks]}
    return {"summary": summary(ws, plan), "decisions": [asdict(d) for d in decisions(ws, plan)], "order": plan.order,
            "items": rows, "choices": [asdict(c) | {"candidates": [asdict(x) | {"total": x.total} for x in c.candidates]}
                                       for c in plan.choices.values()],
            "people": {s.id: people(ws, s) for s in ws.systems}, "notes": notes}


def switch_off(ws: Workspace, sid: str) -> dict:
    """Returns the change to make, or the reasons that stop it."""
    s, plan = ws.system(sid), make_plan(ws)
    if sid not in plan.items:
        return {"allowed": False, "reasons": [f"{s.name} is not being retired in this plan."]}
    if s.status == "off":
        return {"allowed": False, "reasons": [f"{s.name} is already off."]}
    reasons = [c.text for c in switch_off_checks(ws, plan, s) if c.blocking and not c.ok]
    if reasons:
        return {"allowed": False, "reasons": reasons}
    return {"allowed": True, "patch": {"systems": {sid: {"status": "off"}}}}
