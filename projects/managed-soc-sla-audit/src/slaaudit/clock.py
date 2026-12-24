"""Runs the contract clock over one case and says who is right, them or us."""
import math
from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from .contract import PROVIDER_READING, SEVERITIES, Contract, with_clauses
from .records import Case, Event

# Two honest systems can differ by this much; more means the times cannot be compared.
SKEW = timedelta(minutes=1)
HUMAN = ("analyst_started", "finding", "escalated")


@dataclass
class Clock:
    limit: int
    minutes: int | None  # None: it never happened
    met: bool
    paused: int = 0
    stopped_at: str | None = None


@dataclass
class Ruling:
    id: str
    alert_type: str
    severity: str
    outcome: str
    started_at: str | None = None
    triage: Clock | None = None
    escalate: Clock | None = None  # None: nothing had to be escalated
    incident: bool = False
    why: list[dict] = field(default_factory=list)
    rests_on: list[str] = field(default_factory=list)
    if_confirmed: str | None = None
    if_confirmed_why: str | None = None
    split: dict | None = None
    contained_minutes: int | None = None  # from the moment we were told
    over_minutes: int = 0
    notice: dict | None = None
    pauses: list[dict] = field(default_factory=list)
    counted_pauses: list[dict] = field(default_factory=list)


def duration(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h" + (f" {minutes % 60} min" if minutes % 60 else "")


def _minutes(delta: timedelta) -> int:
    return math.ceil(delta.total_seconds() / 60)


def _overlap(spans, start, end) -> timedelta:
    return sum((max(min(b, end) - max(a, start), timedelta(0)) for a, b in spans), timedelta(0))


def _spans(log: list[Event], opens: str, closes: str, end: datetime) -> list[tuple[datetime, datetime]]:
    out, since = [], None
    for e in log:
        if e.event == opens and since is None:
            since = e.time
        elif e.event == closes and since is not None:
            out.append((since, e.time))
            since = None
    return out + ([(since, end)] if since is not None else [])


def _intersect(a, b):
    cuts = [(max(x0, y0), min(x1, y1)) for x0, x1 in a for y0, y1 in b]
    return sorted(c for c in cuts if c[0] < c[1])


def _delivery(log: list[Event], severity_at, contract: Contract) -> datetime | None:
    """When an escalation reached us: at once by a contract channel, otherwise when we acknowledged it."""
    times = []
    for e in log:
        if e.event != "escalated":
            continue
        if e.detail in contract.severities[severity_at(e.time)].channels:
            times.append(e.time)
        else:
            times += [a.time for a in log if a.event == "acknowledged" and a.time >= e.time][:1]
    return min(times, default=None)


def _is_incident(log: list[Event]) -> bool:
    ours = [e.detail for e in log if e.by == "us" and e.event == "closed"]
    if ours:
        return ours[-1] == "incident"
    return any(e.event in ("reopened", "contained") or (e.event == "closed" and e.detail == "incident") for e in log)


def _judge(case: Case, log: list[Event], contract: Contract) -> Ruling:
    log = sorted(log, key=lambda e: e.time)
    first = {}
    for e in log:
        first.setdefault(e.event, e.time)
    clauses = contract.clauses
    r = Ruling(case.id, case.alert_type, case.severity, "cannot_prove", incident=_is_incident(log))

    start = first.get(clauses["starts_at"])
    if start is None:
        what = "alert in our SIEM" if clauses["starts_at"] == "alert_fired" else "case opening at the provider"
        r.why.append({"clause": "starts_at", "text": f"There is no record of the {what}, so no clock can start."})
        return r
    r.started_at = start.isoformat()
    if not any(e.by == "provider" for e in log):
        r.why.append({"clause": None, "text": "The log holds nothing from the provider for this case."})
        return r
    stops = HUMAN + (("automatic_ack",) if clauses["automatic_ack_counts"] else ())
    if any(start - e.time > SKEW and (e.event in stops or e.by == "us") for e in log):
        r.why.append({"clause": None, "text": "Work on the case is stamped before the clock starts. "
                                              "The systems disagree about the time."})
        return r

    end = log[-1].time
    theirs = _spans(log, "clock_paused", "clock_resumed", end)
    pauses = theirs if clauses["pause_needs"] == "any_pause" else \
        _intersect(theirs, _spans(log, "question_received", "answered", end))
    r.pauses = [{"from": a.isoformat(), "to": b.isoformat()} for a, b in theirs]
    r.counted_pauses = [{"from": a.isoformat(), "to": b.isoformat()} for a, b in pauses]

    def elapsed(t: datetime) -> int:
        return max(0, _minutes(t - start - _overlap(pauses, start, t)))

    triaged = min((first[s] for s in stops if s in first), default=None)
    wrongly_closed = "reopened" in first and any(
        e.by == "provider" and e.event == "closed" and e.time <= first["reopened"] for e in log)
    due = "escalated" in first or r.incident

    severity, history = case.severity, [(start, case.severity)]
    level = contract.severities[severity]
    limits = {"triage": level.triage_minutes, "escalate": level.escalate_minutes}

    def severity_at(t: datetime) -> str:
        return [s for since, s in history if since <= t][-1]

    for e in log:
        if e.event != "severity_changed" or e.detail == severity:
            continue
        new, now = contract.severities[e.detail], elapsed(e.time)
        fresh = {"triage": new.triage_minutes, "escalate": new.escalate_minutes}
        if SEVERITIES.index(e.detail) < SEVERITIES.index(severity):
            for k, limit in limits.items():
                limits[k] = min(limit, now + fresh[k])
            r.why.append({"clause": None, "text": f"Raised from {severity} to {e.detail} after {duration(now)}. "
                                                  "The shorter limit runs from that moment."})
            history.append((e.time, e.detail))
        else:
            so_far = [x for x in log if x.time <= e.time]
            told = _delivery(so_far, severity_at, contract)
            late = min(elapsed(triaged), now) > limits["triage"] if triaged else now > limits["triage"]
            late = late or (due and (elapsed(told) if told else now) > limits["escalate"])
            mode = clauses["downgrades_count"]
            if mode == "never" or (mode == "before_deadline" and late):
                reason = "a deadline had already passed" if mode != "never" else "the contract ignores downgrades"
                r.why.append({"clause": "downgrades_count",
                              "text": f"Lowered from {severity} to {e.detail} after {duration(now)}, when {reason}. "
                                      f"It is still judged as {severity}."})
                continue
            limits = fresh
            if mode == "always":
                history = [(start, e.detail)]
            else:
                history.append((e.time, e.detail))
            r.why.append({"clause": "downgrades_count",
                          "text": f"Lowered from {severity} to {e.detail} after {duration(now)}, "
                                  + ("which this reading always accepts." if mode == "always" else "in time.")})
        severity = e.detail
    r.severity = severity

    def clock(kind: str, stop: datetime | None) -> Clock:
        minutes = elapsed(stop) if stop else None
        paused = _minutes(_overlap(pauses, start, stop)) if stop else 0
        return Clock(limits[kind], minutes, minutes is not None and minutes <= limits[kind], paused,
                     stop.isoformat() if stop else None)

    r.triage = clock("triage", triaged)
    delivered = _delivery(log, severity_at, contract)
    if due:
        found = first["reopened"] if wrongly_closed and (delivered is None or first["reopened"] < delivered) else None
        r.escalate = clock("escalate", found or delivered)
        if found:
            r.escalate.met = False
        told = found or delivered
        _explain_escalation(r, log, contract, severity_at, found, delivered)
        attempt = min([t for t in (first.get("escalated"), told) if t], default=None)
        r.over_minutes = max(0, r.escalate.minutes - r.escalate.limit) if told else 0
        if r.incident and told and "contained" in first and first["contained"] >= told:
            waiting = _overlap(pauses, start, attempt)
            r.contained_minutes = _minutes(first["contained"] - told)
            r.split = {"provider": _minutes(max(attempt - start - waiting, timedelta(0))), "handoff": _minutes(told - attempt),
                       "us": _minutes(waiting) + r.contained_minutes}
    else:
        told = None
    _explain_triage(r, first, start, clauses)
    _explain_pauses(r, theirs, pauses, start, clauses, log)
    if clauses["starts_at"] == "alert_fired" and "case_opened" in first and _minutes(first["case_opened"] - start) > 5:
        gap = duration(_minutes(first["case_opened"] - start))
        r.why.append({"clause": "starts_at", "text": f"They opened the case {gap} after our SIEM raised the alert. "
                                                     "The contract starts the clock at the alert."})

    met = r.triage.met and (r.escalate is None or r.escalate.met)
    r.outcome = {(True, True): "agreed_met", (True, False): "contest", (False, False): "agreed_missed",
                 (False, True): "in_their_favour"}[case.reported_met, met]
    if r.incident and case.data == "member_data":
        r.notice = _notice(log, told, contract)
    return r


def _explain_triage(r: Ruling, first: dict, start: datetime, clauses: dict) -> None:
    t = r.triage
    if t.minutes is None:
        r.why.insert(0, {"clause": None, "text": "No analyst action is on record."})
        return
    text = f"Triage took {duration(t.minutes)}, limit {duration(t.limit)}."
    if "automatic_ack" in first and not t.met and not clauses["automatic_ack_counts"]:
        after = duration(_minutes(first["automatic_ack"] - start))
        r.why.insert(0, {"clause": "automatic_ack_counts",
                         "text": f"{text} The acknowledgement after {after} was automatic. No person had looked."})
    else:
        r.why.insert(0, {"clause": None, "text": text})


def _explain_escalation(r, log, contract, severity_at, found, delivered) -> None:
    limit = duration(r.escalate.limit)
    wrong = next((e for e in log if e.event == "escalated"
                  and e.detail not in contract.severities[severity_at(e.time)].channels), None)
    if found:
        text = f"They closed it as benign. We reopened it after {duration(r.escalate.minutes)} and it was an incident."
    elif delivered is None and wrong:
        text = f"They used {wrong.detail}, which the contract does not accept for {severity_at(wrong.time)}, " \
               "and we never acknowledged it."
    elif delivered is None:
        text = "It was an incident and no escalation is on record."
    elif wrong and not any(e.event == "escalated" and e.time == delivered for e in log):
        text = f"They used {wrong.detail}, which the contract does not accept for {severity_at(wrong.time)}. " \
               f"It counts from our acknowledgement, after {duration(r.escalate.minutes)}, limit {limit}."
    else:
        text = f"We were told after {duration(r.escalate.minutes)}, limit {limit}."
    r.why.append({"clause": "channels" if wrong and not found else None, "text": text})


def _explain_pauses(r, theirs, counted, start, clauses, log) -> None:
    if not theirs:
        return
    total = _minutes(_overlap(theirs, start, datetime.max.replace(tzinfo=start.tzinfo)))
    ours = _minutes(_overlap(counted, start, datetime.max.replace(tzinfo=start.tzinfo)))
    if clauses["pause_needs"] == "any_pause":
        text = f"This reading accepts the whole pause of {duration(total)}."
    elif ours == 0:
        text = f"They stopped the clock for {duration(total)}. We have no record of an open question, so none counts."
    elif ours < total:
        text = f"They stopped the clock for {duration(total)}. Our answer was outstanding for {duration(ours)} of it, " \
               "so only that counts."
    else:
        text = f"They were waiting for our answer for {duration(ours)}. That time is ours and is taken off."
    r.why.append({"clause": "pause_needs", "text": text})


def _notice(log: list[Event], told: datetime | None, contract: Contract) -> dict | None:
    theirs = min((e.time for e in log if e.event in ("finding", "escalated")), default=None)
    ours = min([e.time for e in log if e.event in ("acknowledged", "reopened")] + ([told] if told else []),
               default=None)
    first = min([t for t in (theirs, ours) if t], default=None)
    if first is None:
        return None
    window = timedelta(hours=contract.customer_notice_hours)
    local = first.astimezone(ZoneInfo(contract.time_zone)).date()
    return {"provider_knew": theirs.isoformat() if theirs else None, "we_knew": ours.isoformat() if ours else None,
            "customer_by_provider": (theirs + window).isoformat() if theirs else None,
            "customer_by_us": (ours + window).isoformat() if ours else None,
            "passed": first + window < datetime.combine(contract.report_received, time(), ZoneInfo(contract.time_zone)),
            "outer_limit": (local + timedelta(days=60)).isoformat()}


def rule(case: Case, log: list[Event], contract: Contract) -> Ruling:
    counted = [e for e in log if e.proof != "claimed"]
    r = _judge(case, counted, contract)
    if len(counted) != len(log):
        everything = [replace(e, proof="confirmed") for e in log]
        then = _judge(case, everything, contract)
        r.if_confirmed = then.outcome
        late = then.triage and not then.triage.met
        r.if_confirmed_why = then.why[0]["text"] if late or not then.escalate else next(
            (w["text"] for w in then.why if w["text"].startswith(("We were told", "They used", "They closed"))), None)
    if r.outcome == "contest":
        r.rests_on = [k for k, v in PROVIDER_READING.items() if contract.clauses[k] != v
                      and _judge(case, counted, with_clauses(contract, {k: v})).outcome == "agreed_met"]
    return r
