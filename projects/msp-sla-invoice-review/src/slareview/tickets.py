"""Runs the contract's clock over one ticket's history and compares the outcome with the provider's report."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from .contract import Calendar, Contract, Review
from .files import Ticket

RUNNING = {"new", "open", "assigned", "in progress"}
DONE = {"resolved", "closed"}
VOID = {"cancelled", "closed as duplicate"}

CLAUSE = {
    "no_question": "Waiting on user stops the clock only once the user has been asked something",
    "answered": "The clock starts again when the user answers",
    "no_case": "Waiting on vendor stops the clock only with a vendor case number",
    "hold": "Only Waiting on user and Waiting on vendor can stop the clock",
    "downgrade": "A priority may be lowered only with the customer's approval",
    "reopened": "A ticket reopened within the reopen period was never resolved; its clock carries on",
    "auto_reply": "An automatic reply is not a response",
    "exclusion": "Only a duplicate of a listed ticket, or one the user cancelled in time, may be left out",
    "left_out": "A ticket counts as missed when its target runs out, even while it is open",
    "over_target": "The time counted is over the target",
    "late_reply": "The first reply came after the response target",
    "in_favour": "The provider reported a miss that the contract does not count",
    "differs": "The result follows from the ticket history",
    "other_month": "A ticket counts once, in the month it was resolved or its target ran out, whichever came first",
}
LABEL = {
    "no_question": "Paused, user never asked", "answered": "Paused after the user answered",
    "no_case": "Vendor wait, no case number", "hold": "Paused by a status the contract does not know",
    "downgrade": "Priority lowered, no approval", "reopened": "Reopened after the fix",
    "auto_reply": "Automatic reply counted", "exclusion": "Left out without a valid reason",
    "left_out": "Ran out while open, no result reported", "over_target": "Simply over target",
    "late_reply": "First reply was late", "in_favour": "Provider reported a miss too many",
    "differs": "Report and history differ", "other_month": "Belongs to another month",
}
WORDS = {"met": "met", "missed": "missed", "excluded": "left out", "other_month": "in another month"}
CAN_ACCEPT = {"no_question", "answered", "no_case", "hold", "downgrade", "reopened", "auto_reply", "exclusion"}


@dataclass
class Span:
    a: datetime
    b: datetime
    status: str
    runs: bool
    kind: str = ""


@dataclass
class Finding:
    kind: str
    at: datetime
    to: datetime | None
    text: str


@dataclass
class Clock:
    used: int
    target: int
    breach: datetime | None
    always: bool
    start: datetime


def judge(ticket: Ticket, contract: Contract, review: Review, accepted: set[str], ids: set[str],
          cal: Calendar) -> dict:
    out = _judge(ticket, contract, review, accepted, ids, cal)
    before = (out["response"]["result"], out["resolution"]["result"])
    for f in out["findings"]:
        f["decisive"] = False
        if f["can_accept"] and not f["accepted"]:
            other = _judge(ticket, contract, review, accepted | {f["id"]}, ids, cal)
            f["decisive"] = (other["response"]["result"], other["resolution"]["result"]) != before
    return out


def _judge(ticket: Ticket, contract: Contract, review: Review, accepted: set[str], ids: set[str],
           cal: Calendar) -> dict:
    horizon = cal.local(f"{review.today + timedelta(days=1)}T00:00")
    findings: list[Finding] = []

    def fid(kind: str, at: datetime) -> str:
        return f"{ticket.id}:{kind}:{at.astimezone(cal.tz):%Y-%m-%dT%H:%M}"

    def allowed(kind: str, at: datetime) -> bool:
        return fid(kind, at) in accepted

    spans, end, void = _spans(ticket, contract, horizon, findings, allowed)
    clock = _clock(ticket, contract, cal, spans, end or horizon, findings, allowed)

    said_response, said_resolution = ticket.reported_response, ticket.reported_resolution
    excluded = bool(void) and (void.value.lower() == "closed as duplicate"
                               and void.ref in ids and void.ref != ticket.id
                               or void.value.lower() == "cancelled" and void.by == "user" and not clock.breach)
    if "excluded" in (said_response, said_resolution) and not excluded:
        at = void.at if void else ticket.opened
        reason = f"closed as '{void.value}'{f' ({void.ref})' if void.ref else ''}" if void else "no reason in the history"
        findings.append(Finding("exclusion", at, None, f"Left out of the report: {reason}."))
        excluded = allowed("exclusion", at)

    month = review.period

    def outcome(breach, done):
        at = breach or done
        if excluded:
            return "excluded"
        if not at:
            return "pending"
        if f"{at.astimezone(cal.tz):%Y-%m}" != month:
            return "other_month"
        return "missed" if breach else "met"

    first = contract.targets[ticket.priority]
    always = first.around_the_clock
    replies = [e.at for e in ticket.events if e.kind == "message" and e.by == "tech"]
    human = min([*replies[:1], *([end] if end else [])], default=None)
    robot = next((e.at for e in ticket.events if e.kind == "message" and e.by == "system"), None)
    in_time = robot and cal.minutes(ticket.opened, robot, always) <= first.response
    used = cal.minutes(ticket.opened, human or horizon, always)
    late = used > first.response
    if late and in_time and said_response == "met":
        findings.append(Finding("auto_reply", robot, human, "The only reply inside the target was automatic."))
        if allowed("auto_reply", robot):
            human, late = robot, False
            used = cal.minutes(ticket.opened, robot, always)
    response = outcome(cal.advance(ticket.opened, first.response, always) if late else None, human)
    resolution = outcome(clock.breach, end)

    kept = []
    for f in findings:
        minutes = cal.minutes(f.at, f.to, clock.always) if f.to else 0
        if f.kind in ("no_question", "answered", "no_case", "hold") and not minutes:
            continue
        kept.append((f, minutes))
    open_kinds = {f.kind for f, _ in kept if not allowed(f.kind, f.at)}

    def add(kind: str, at: datetime, text: str):
        kept.append((Finding(kind, at, None, text), 0))

    limits = f"{span(clock.used)} against {span(clock.target)}"
    if resolution == "missed":
        if said_resolution == "":
            state = f"fixed {cal.show(end)}" if end else "still open"
            add("left_out", clock.breach, f"Target ran out {cal.show(clock.breach)}, {state}. The report has no result.")
        elif said_resolution == "met" and not open_kinds - {"auto_reply"}:
            add("over_target", clock.breach, f"The clock ran {limits}.")
    if response == "missed" and said_response == "met" and "auto_reply" not in open_kinds:
        add("late_reply", ticket.opened, f"First reply after {span(used)} against {span(first.response)}.")
    if "missed" in (said_response, said_resolution):
        if said_resolution == "missed" and resolution == "met":
            add("in_favour", end, f"The clock ran {limits}. The provider gains this one.")
        if said_response == "missed" and response == "met":
            add("in_favour", human, f"First reply after {span(used)} against {span(first.response)}.")
    if resolution == "other_month" and said_resolution in ("met", "missed"):
        at = clock.breach or end
        what = "ran out" if clock.breach else "was met"
        add("other_month", at, f"The target {what} {cal.show(at)}, so it belongs to {at.astimezone(cal.tz):%B}.")

    def differs(said, result):
        return result in ("met", "missed", "excluded") and said != result or result == "other_month" and said != ""

    changed = differs(said_response, response) or differs(said_resolution, resolution)
    if changed and not kept:
        pairs = (("First response", said_response, response), ("Resolution", said_resolution, resolution))
        words = [f"{name} reported as {said or 'nothing'}, by the history {WORDS[result]}."
                 for name, said, result in pairs if differs(said, result)]
        add("differs", ticket.opened, " ".join(words))

    listed = []
    for f, minutes in kept:
        listed.append({
            "id": fid(f.kind, f.at), "kind": f.kind, "label": LABEL[f.kind], "clause": CLAUSE[f.kind],
            "text": f.text, "from": cal.show(f.at), "to": cal.show(f.to) if f.to else "", "minutes": minutes,
            "can_accept": f.kind in CAN_ACCEPT, "accepted": f.kind in CAN_ACCEPT and allowed(f.kind, f.at)})

    return {
        "ticket": ticket.id, "summary": ticket.summary, "requester": ticket.requester,
        "priority": ticket.priority, "opened": cal.show(ticket.opened),
        "response": {"reported": said_response, "result": response, "used": used, "target": first.response},
        "resolution": {"reported": said_resolution, "result": resolution, "used": clock.used, "target": clock.target,
                       "breach_at": cal.show(clock.breach) if clock.breach else "", "end": cal.show(end) if end else ""},
        "changed": changed,
        "findings": listed,
        "clock_from": cal.show(clock.start), "around_the_clock": clock.always,
        "timeline": [{
            "from": cal.show(s.a), "to": cal.show(s.b), "status": s.status, "runs": s.runs,
            "provider_runs": s.status.lower() in RUNNING, "stopped": s.status.lower() in DONE,
            "minutes": cal.minutes(max(s.a, clock.start), s.b, clock.always), "kind": s.kind,
        } for s in spans if s.b > clock.start],
    }


def span(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return " ".join(p for p in (f"{h} h" if h else "", f"{m} min" if m or not h else "") if p)


def _spans(ticket, contract, horizon, findings, allowed):
    """The history as stretches of running and stopped time, when the ticket ended, and the event that voided it."""
    moves = [e for e in ticket.events if e.kind == "status"]
    spans: list[Span] = []
    since, status, ref = ticket.opened, "New", ""
    end = void = None
    for i, e in enumerate(moves):
        now = e.value.lower()
        if end:
            if now in DONE | VOID:
                continue
            if e.at - end > timedelta(days=contract.reopen_days):
                break
            again = next((m.at for m in moves[i + 1:] if m.value.lower() in DONE | VOID), None)
            findings.append(Finding("reopened", end, None, f"Reopened after the first fix, then "
                                    f"{'fixed again' if again else 'left open'}."))
            if allowed("reopened", end):
                break
            spans.append(Span(end, e.at, "Resolved", False))
            end = None
        else:
            spans += _stretch(ticket, contract, since, e.at, status, ref, findings, allowed)
        if now in DONE | VOID:
            end = e.at
            if now in VOID:
                void = e
                break
        since, status, ref = e.at, e.value, e.ref
    if not end:
        spans += _stretch(ticket, contract, since, horizon, status, ref, findings, allowed)
    return spans, end, void


def _stretch(ticket, contract, a, b, status, ref, findings, allowed) -> list[Span]:
    name = status.lower()
    if b <= a:
        return []
    if name in RUNNING:
        return [Span(a, b, status, True)]
    if name == "waiting on user":
        return _waiting(ticket, contract, a, b, status, findings, allowed)
    if name == "waiting on vendor" and ref:
        return [Span(a, b, status, False)]
    kind = "no_case" if name == "waiting on vendor" else "hold"
    text = "No vendor case number was recorded." if kind == "no_case" else f"'{status}' is not a pause in the contract."
    findings.append(Finding(kind, a, b, text))
    return [Span(a, b, status, not allowed(kind, a), kind)]


def _waiting(ticket, contract, a, b, status, findings, allowed) -> list[Span]:
    """Stopped only while a question to the user is unanswered."""
    talk = [e for e in ticket.events if e.kind == "message" and e.by in ("tech", "user") and e.at < b]
    recent = [e for e in talk if a - timedelta(minutes=contract.question_grace) <= e.at <= a]
    asked, ever = bool(recent) and recent[-1].by == "tech", False
    spans: list[Span] = []

    def close(x, y):
        nonlocal ever
        if y <= x:
            return
        if asked:
            ever = True
            spans.append(Span(x, y, status, False))
            return
        kind = "answered" if ever else "no_question"
        text = "The user had answered; nobody took the ticket up." if ever else "No question to the user was recorded."
        findings.append(Finding(kind, x, y, text))
        spans.append(Span(x, y, status, not allowed(kind, x), kind))

    since = a
    for e in talk:
        if e.at <= a or (e.by == "tech") == asked:
            continue
        close(since, e.at)
        since, asked = e.at, e.by == "tech"
    close(since, b)
    return spans


def _clock(ticket, contract, cal, spans, stop, findings, allowed) -> Clock:
    """Counts running time against the target in force. A raise starts afresh; an approved cut widens the target."""
    level, start = ticket.priority, ticket.opened

    def count(until) -> Clock:
        t = contract.targets[level]
        used, breach = 0, None
        for s in spans:
            a, b = max(s.a, start), min(s.b, until)
            if not s.runs or b <= a:
                continue
            m = cal.minutes(a, b, t.around_the_clock)
            if breach is None and used + m > t.resolution:
                breach = cal.advance(a, t.resolution - used, t.around_the_clock)
            used += m
        return Clock(used, t.resolution, breach, t.around_the_clock, start)

    for e in ticket.events:
        if e.kind != "priority" or e.value == level or e.at >= stop:
            continue
        if count(e.at).breach:
            break
        if e.value < level:
            level, start = e.value, e.at
            continue
        if e.by != "it" and not e.ref:
            findings.append(Finding("downgrade", e.at, None, f"Lowered from {level} to {e.value} with no approval."))
            if not allowed("downgrade", e.at):
                continue
        level = e.value
    return count(stop)
