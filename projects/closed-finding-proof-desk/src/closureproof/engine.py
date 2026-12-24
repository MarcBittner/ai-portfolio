"""The rules. A finding is one (asset, vuln) pair, however many tickets it has had."""
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

from .parse import SEVERITIES, DataError, Dataset, Ticket

COVERAGE_DAYS = 30
TIMELINE_EVENTS = 20
MAX_WORK = 300_000
APPROVERS = {"director": 1, "vp": 2, "ciso": 3}


@dataclass(frozen=True)
class Policy:
    critical: int = 15
    high: int = 30
    medium: int = 90
    low: int = 180
    kev: int = 14
    exception_days: int = 90


def due_date(start: date, severity: str, kev_listed: date | None, policy: Policy) -> date:
    due = start + timedelta(days=getattr(policy, severity))
    if kev_listed:
        due = min(due, max(start, kev_listed) + timedelta(days=policy.kev))
    return due


def in_scope(severity: str, kev: date | None, scope: str) -> bool:
    return scope == "all" or severity == "critical" or kev is not None


@dataclass
class Finding:
    tickets: list[Ticket]
    severity: str
    kev: date | None
    first_seen: date
    due: date
    verdict: str = ""
    cause: str | None = None
    fixed_on: date | None = None
    evidence_on: date | None = None
    last_found: date | None = None
    by_retest: bool = False

    @property
    def last(self) -> Ticket:
        return self.tickets[-1]


def seen_by(data: Dataset, as_of: date) -> Dataset:
    """The exports as they stood on the report date."""
    tickets = [t if not t.closed or t.closed <= as_of else replace(t, status="open", closed=None, reason="")
               for t in data.tickets if t.opened <= as_of]
    tickets = [t if not t.kev_listed or t.kev_listed <= as_of else replace(t, kev_listed=None) for t in tickets]
    assets = {n: a if not a.retired or a.retired <= as_of else replace(a, retired=None) for n, a in data.assets.items()}
    return Dataset(tickets, sorted((s for s in data.scans if s.date <= as_of), key=lambda s: s.date), assets,
                   [e for e in data.exceptions if e.approved <= as_of],
                   [r for r in data.retests if r.date <= as_of])


def exception_problem(f: Finding, records: list, as_of: date, policy: Policy) -> str | None:
    if not records:
        return "missing"
    record = max(records, key=lambda e: (e.approved, e.expires))
    needed = "ciso" if f.kev else "vp" if f.severity == "critical" else "director"
    if record.expires < as_of:
        return "expired"
    if APPROVERS[record.approver] < APPROVERS[needed]:
        return "approver"
    if not record.control and (f.kev or f.severity in ("high", "critical")):
        return "control"
    limit = policy.exception_days if f.kev or f.severity == "critical" else policy.exception_days * 2
    if (record.expires - record.approved).days > limit:
        return "too_long"
    return None


def judge(f: Finding, scans: list, retests: list, retired: date | None) -> None:
    """Sets the verdict of a closed ticket from the scans and retests around the closure."""
    t = f.last
    if t.reason == "false_positive":
        checks = [r for r in retests if r.date >= t.opened]
        if not checks:
            f.verdict, f.cause = "no_proof", "no_second_check"
        else:
            f.verdict = "false_positive" if checks[-1].result == "pass" else "still_there"
            f.evidence_on, f.by_retest = checks[-1].date, True
        return
    if t.reason == "retired":
        answered = [s for s in scans if s.date > (retired or t.closed)]
        if answered:
            f.verdict, f.cause, f.evidence_on = "still_there", "host_answers", answered[-1].date
        elif retired:
            f.verdict, f.fixed_on, f.evidence_on = "proven", max(t.closed, retired), retired
        else:
            f.verdict, f.cause = "no_proof", "no_record"
        return

    # (date, present?) sorts so that on one day "still present" outranks "clean".
    failed = [r.date for r in retests if r.result == "fail"]
    last_found = f.last_found = max([s.date for s in scans if t.vuln in s.found] + failed, default=None)
    events = [(s.date, True) for s in scans if t.vuln in s.found and s.date > t.closed]
    events += [(day, True) for day in failed if day >= t.closed]
    # A pass older than the last sighting says nothing about the flaw that was seen after it.
    events += [(r.date, False) for r in retests if r.result == "pass" and r.date >= t.opened
               and not (last_found and r.date <= last_found)]

    def after_the_flaw(day: date) -> bool:
        """A clean scan counts once the flaw has been seen; otherwise only from the closure on."""
        return day > last_found if last_found else day >= t.closed

    if t.check != "manual":
        events += [(s.date, False) for s in scans if t.vuln not in s.found and after_the_flaw(s.date)
                   and (t.check == "remote" or s.login == "yes")]
    if not events:
        f.verdict = "no_proof"
        if t.check == "manual":
            f.cause = "no_retest"
        elif t.check == "auth" and any(s.login != "yes" and after_the_flaw(s.date) for s in scans):
            f.cause = "login_failed"
        else:
            f.cause = "not_scanned"
        return
    events.sort()
    when, present = events[-1]
    f.evidence_on = when
    if present:
        f.verdict = "still_there"
        f.by_retest = when in failed
        return
    f.verdict = "proven"
    came_back = max((day for day, there in events if there and day >= t.closed), default=None)
    f.fixed_on = next(day for day, there in events if not there and day > came_back) if came_back else t.closed


def build(data: Dataset, as_of: date, policy: Policy) -> list[Finding]:
    groups: dict[tuple, list[Ticket]] = defaultdict(list)
    for t in sorted(data.tickets, key=lambda t: (t.opened, t.id)):
        groups[(t.asset, t.vuln)].append(t)
    scans = defaultdict(list)
    for s in data.scans:
        scans[s.asset].append(s)
    retests, exceptions = defaultdict(list), defaultdict(list)
    for r in sorted(data.retests, key=lambda r: (r.date, r.result == "fail")):
        retests[r.ticket].append(r)
    for e in data.exceptions:
        exceptions[e.ticket].append(e)

    findings = []
    for (asset, vuln), tickets in groups.items():
        severity = max((s for t in tickets for s in (t.severity, t.source_severity)), key=SEVERITIES.index)
        kev = min((t.kev_listed for t in tickets if t.kev_listed), default=None)
        first_seen = min([t.opened for t in tickets] + [s.date for s in scans[asset] if vuln in s.found])
        f = Finding(tickets, severity, kev, first_seen, due_date(first_seen, severity, kev, policy))
        if f.last.status == "closed":
            pooled = sorted((r for t in tickets for r in retests[t.id]), key=lambda r: (r.date, r.result == "fail"))
            known = data.assets.get(asset)
            judge(f, scans[asset], pooled, known.retired if known else None)
        elif f.last.status == "accepted":
            f.cause = exception_problem(f, exceptions[f.last.id], as_of, policy)
            f.verdict = "bad_exception" if f.cause else "accepted"
        else:
            f.verdict = "open"
        findings.append(f)
    return findings


def rate(rows: list[tuple[bool, bool]]) -> dict:
    total = sum(counted for counted, _ in rows)
    met = sum(counted and ok for counted, ok in rows)
    return {"met": met, "total": total, "pct": int(100 * met / total + 0.5) if total else None}


def tracker_view(data: Dataset, as_of: date, scope: str, policy: Policy) -> dict:
    """What a ticket system reports: per ticket, its own severity and clock, Closed means fixed."""
    rows = []
    for t in data.tickets:
        if t.status == "accepted" or t.reason == "false_positive" or not in_scope(t.severity, t.kev_listed, scope):
            continue
        due = due_date(t.opened, t.severity, t.kev_listed, policy)
        claimed = t.status == "closed"
        rows.append((claimed or as_of > due, claimed and t.closed <= due))
    return rate(rows)


STEPS = [
    ("one_clock", "One clock per finding: it runs from the first sighting, not the newest ticket"),
    ("severity", "The higher of ticket and scanner severity sets the deadline"),
    ("exceptions", "Exceptions that do not hold count as open"),
    ("still_there", "Closed while the flaw was still there"),
    ("no_proof", "Closed, but nothing shows it was fixed or not real"),
]


def state(f: Finding, level: int, as_of: date, scope: str, policy: Policy) -> tuple[bool, bool]:
    """(counted, met) after applying the first `level` corrections."""
    severity = f.severity if level >= 2 else f.last.severity
    if not in_scope(severity, f.kev, scope) or f.verdict == "false_positive" and level >= 5:
        return False, False
    if f.last.reason == "false_positive" and level < 5:
        return False, False
    if f.last.status == "accepted" and (level < 3 or f.verdict == "accepted"):
        return False, False
    due = due_date(f.first_seen, severity, f.kev, policy)
    holds = f.last.status == "closed"
    if level >= 4 and f.verdict == "still_there" or level >= 5 and f.verdict != "proven":
        holds = False
    fixed = f.fixed_on if level >= 4 and f.fixed_on else f.last.closed
    return holds or as_of > due, holds and fixed <= due


def moved_by_clock(f: Finding, as_of: date, scope: str, policy: Policy) -> bool:
    """Whether counting per finding from the first sighting differs from counting per ticket."""
    if len(f.tickets) > 1:
        return any(in_scope(t.severity, t.kev_listed, scope) for t in f.tickets)
    by_ticket = replace(f, first_seen=f.last.opened)
    return state(by_ticket, 1, as_of, scope, policy) != state(f, 1, as_of, scope, policy)


def outcome(f: Finding, as_of: date) -> tuple[str, int]:
    if f.verdict in ("accepted", "false_positive"):
        return "excluded", 0
    if f.verdict == "no_proof":
        return "unproven", max(0, (as_of - f.due).days)
    if f.verdict == "proven":
        late = (f.fixed_on - f.due).days
        return ("late", late) if late > 0 else ("on_time", 0)
    over = (as_of - f.due).days
    return ("overdue", over) if over > 0 else ("not_due", 0)


def words(f: Finding, as_of: date) -> tuple[str, str]:
    """(why the finding stands where it does, what to do next)."""
    t = f.last
    asset, since = t.asset, t.closed
    after = "since the flaw was last seen" if f.last_found else "since the closure"
    if f.verdict == "no_proof":
        return {
            "login_failed": ((f"Closed {since}. No scan of {asset} has logged in {after}, so "
                              "none could tell whether it is gone."),
                             f"Fix the scan credentials on {asset}, then rescan."),
            "not_scanned": (f"Closed {since}. No scan of {asset} {after} could show it is gone.",
                            f"Run {'an authenticated scan' if t.check == 'auth' else 'a scan'} of {asset}."),
            "no_retest": (f"A tester found this. It was closed {since}, and no retest has passed {after}.",
                          f"Book a retest of {t.id}."),
            "no_record": (f"Closed as retired {since}, but the asset list has no retirement date for {asset}.",
                          f"Get the decommission record for {asset}."),
            "no_second_check": (f"Closed as a false positive {since} with no second check.",
                                f"Have a second tester confirm {t.id}."),
        }[f.cause]
    if f.verdict == "still_there":
        if f.cause == "host_answers":
            return (f"Closed as retired, but {asset} still answered a scan on {f.evidence_on}.",
                    f"Reopen {t.id}. Find out who runs {asset}.")
        return (f"Marked closed, but a {'retest' if f.by_retest else 'scan'} on {f.evidence_on} still found it.",
                f"Reopen {t.id} with the original date, {f.first_seen}.")
    if f.verdict == "bad_exception":
        needed = "the CISO" if f.kev else "a VP or the CISO" if f.severity == "critical" else "a director or above"
        why, act = {
            "missing": ("Marked accepted with no exception on file.", "File an exception or reopen"),
            "expired": ("The exception has expired.", "Renew it or reopen"),
            "approver": (f"Approved below the level needed: {needed} must sign.", f"Get sign-off from {needed} for"),
            "control": ("The exception names no compensating control.", "Name a compensating control for"),
            "too_long": ("The exception runs longer than policy allows.", "Shorten and re-approve the exception for"),
        }[f.cause]
        return why, f"{act} {t.id}."
    if f.verdict == "accepted":
        return "A valid exception covers it, so it is left out of the rate.", "Review before it expires."
    if f.verdict == "false_positive":
        return f"A second check on {f.evidence_on} agreed it is not real.", "Nothing."
    if f.verdict == "proven":
        how = "The asset is retired and has not answered since." if t.reason == "retired" else \
            f"Clean evidence dated {f.evidence_on}."
        return how, "Nothing." if f.fixed_on <= f.due else "Nothing now. It counts as late."
    over = (as_of - f.due).days
    return (f"Open, {over} days past due." if over > 0 else f"Open, due {f.due}.",
            f"Chase the owner of {t.id}." if over > 0 else "On track.")


def timeline(f: Finding, data: Dataset, scans: list) -> list[dict]:
    t = f.last
    ids = {x.id for x in f.tickets}
    events = [(x.opened, f"{x.id} opened as {x.severity}", "plain") for x in f.tickets]
    events += [(x.closed, f"{x.id} closed: {x.reason.replace('_', ' ')}", "claim") for x in f.tickets if x.closed]
    for s in scans:
        if s.date < f.first_seen:
            continue
        login = {"yes": "logged in", "failed": "login failed", "none": "no login"}[s.login]
        if t.vuln in s.found:
            events.append((s.date, f"Scan ({login}) found it", "bad"))
        elif s.login == "yes" or t.check == "remote":
            events.append((s.date, f"Scan ({login}) did not find it", "good" if t.check != "manual" else "plain"))
        else:
            events.append((s.date, f"Scan ({login}) could not check it", "warn"))
    events += [(r.date, "Retest passed" if r.result == "pass" else "Retest failed: still there", "good" if r.result == "pass" else "bad")
               for r in data.retests if r.ticket in ids]
    events += [(e.approved, f"Exception signed by {e.approver}, expires {e.expires}", "claim")
               for e in data.exceptions if e.ticket in ids]
    known = data.assets.get(t.asset)
    if known and known.retired:
        events.append((known.retired, "Asset list: retired", "plain"))
    if f.kev:
        events.append((f.kev, "Listed as known exploited (KEV)", "bad"))
    events.append((f.due, f"Due date ({'KEV' if f.kev else f.severity} rule)", "due"))
    events.sort(key=lambda e: e[0])
    if len(events) > TIMELINE_EVENTS:
        hidden = events[2:3 - TIMELINE_EVENTS]
        gap = (hidden[-1][0], f"{len(hidden)} events up to this date not shown", "plain")
        events = [*events[:2], gap, *events[3 - TIMELINE_EVENTS:]]
    return [{"date": d.isoformat(), "what": what, "tone": tone} for d, what, tone in events]


ORDER = {"still_there": 0, "bad_exception": 1, "open": 2, "no_proof": 3, "proven": 5, "accepted": 7,
         "false_positive": 8}


def urgency(row: dict) -> tuple:
    rank = ORDER[row["verdict"]]
    if row["outcome"] == "not_due":
        rank = 4
    if row["outcome"] == "late":
        rank = 5
    if row["outcome"] == "on_time":
        rank = 6
    return rank, not row["kev"], -SEVERITIES.index(row["severity"]), -row["days_over"], row["key"]


def team_of(data: Dataset, asset: str) -> str:
    return data.assets[asset].team if asset in data.assets else "No owner on record"


def scan_plan(findings: list[Finding], data: Dataset) -> list[dict]:
    """One row per piece of work, the one that settles the most exploited and critical closures first."""
    groups: dict[tuple, list[Finding]] = defaultdict(list)
    for f in findings:
        if f.verdict != "no_proof":
            continue
        kind = {"login_failed": "scan", "not_scanned": "scan", "no_record": "record"}.get(f.cause, "retest")
        groups[(f.last.asset, kind)].append(f)
    plan = []
    for (asset, kind), group in groups.items():
        if kind == "scan" and any(f.cause == "login_failed" for f in group):
            action = f"Fix scan login, rescan {asset}"
        else:
            action = {"scan": f"Scan {asset}", "record": f"Get retirement record for {asset}",
                      "retest": f"Retest on {asset}"}[kind]
        plan.append({"action": action, "team": team_of(data, asset), "settles": len(group),
                     "kev": sum(bool(f.kev) for f in group),
                     "critical": sum(f.severity == "critical" for f in group),
                     "tickets": sorted(f.last.id for f in group)})
    return sorted(plan, key=lambda p: (-p["kev"], -p["critical"], -p["settles"], p["action"]))


def coverage(data: Dataset, as_of: date) -> dict:
    since = as_of - timedelta(days=COVERAGE_DAYS)
    deep = {s.asset for s in data.scans if s.login == "yes" and s.date >= since}
    live = sorted(n for n, a in data.assets.items() if not a.retired)
    return {"days": COVERAGE_DAYS, "live": len(live), "covered": sum(n in deep for n in live),
            "silent": [n for n in live if n not in deep],
            "unlisted": sorted({s.asset for s in data.scans} - set(data.assets))}


def evaluate(data: Dataset, as_of: date, policy: Policy, scope: str = "critical_kev") -> dict:
    data = seen_by(data, as_of)
    by_asset = defaultdict(list)
    for s in data.scans:
        by_asset[s.asset].append(s)
    if sum(len(by_asset.get(t.asset, ())) for t in data.tickets) > MAX_WORK:
        raise DataError(["Too much scan history per ticket for this demo. Send fewer scan rows."])
    every = build(data, as_of, policy)
    findings = [f for f in every if in_scope(f.severity, f.kev, scope)]
    reported = tracker_view(data, as_of, scope, policy)

    steps = [{"key": "tracker", "label": "What the ticket tracker says", **reported, "tickets": []}]
    before = [state(f, 1, as_of, scope, policy) for f in every]
    for level, (key, label) in enumerate(STEPS, start=1):
        now = [state(f, level, as_of, scope, policy) for f in every]
        if level == 1:
            changed = [t.id for f in every if moved_by_clock(f, as_of, scope, policy) for t in f.tickets]
        else:
            changed = [f.last.id for f, a, b in zip(every, before, now) if a != b]
        steps.append({"key": key, "label": label, **rate(now), "tickets": sorted(changed)})
        before = now

    rows = []
    for f in findings:
        t = f.last
        result, days_over = outcome(f, as_of)
        why, action = words(f, as_of)
        known = data.assets.get(t.asset)
        rows.append({
            "key": f"{t.asset}|{t.vuln}", "ticket": t.id, "tickets": [x.id for x in f.tickets], "asset": t.asset,
            "team": team_of(data, t.asset), "pci": bool(known and known.pci), "vuln": t.vuln, "title": t.title,
            "severity": f.severity, "ticket_severity": t.severity, "kev": bool(f.kev), "check": t.check,
            "claim": {"open": "Open", "accepted": "Risk accepted"}.get(t.status, f"Closed {t.closed}"),
            "verdict": f.verdict, "cause": f.cause, "outcome": result, "days_over": days_over,
            "first_seen": f.first_seen.isoformat(), "due": f.due.isoformat(), "why": why, "action": action,
            "timeline": timeline(f, data, by_asset.get(t.asset, [])),
        })
    rows.sort(key=urgency)

    teams: dict[str, dict] = {}
    for r in rows:
        team = teams.setdefault(r["team"], {"team": r["team"], "reopen": 0, "unproven": 0, "overdue": 0, "late": 0})
        if r["verdict"] == "still_there":
            team["reopen"] += 1
        elif r["verdict"] == "no_proof":
            team["unproven"] += 1
        elif r["outcome"] == "overdue":
            team["overdue"] += 1
        elif r["outcome"] == "late":
            team["late"] += 1

    return {
        "as_of": as_of.isoformat(), "scope": scope, "reported": reported,
        "proven": {k: steps[-1][k] for k in ("met", "total", "pct")}, "steps": steps, "findings": rows,
        "teams": sorted(teams.values(), key=lambda t: (-t["reopen"], -t["overdue"], -t["unproven"], t["team"])),
        "plan": scan_plan(findings, data), "coverage": coverage(data, as_of),
    }
