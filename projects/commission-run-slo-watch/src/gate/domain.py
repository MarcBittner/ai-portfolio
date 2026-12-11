"""Commission run SLO watch: one customer's nightly commission job log and its payroll cutoff in, one alert decision out."""

from __future__ import annotations

NAME = "commission-run-slo-watch"
TITLE = "Did every customer's commission run reach payroll by 05:00?"
TAGLINE = "Each customer's nightly job syncs deals from its CRM, credits them to reps, calculates every rep's commission and publishes the payout file to that customer's payroll system before its cutoff. A model proposes whether to page, ticket or stay quiet for each run; code re-derives the answer from the job log and rejects any alert that is late, wrong or noise. A second gate decides whether a release may be promoted after a staging replay of real plans."
INPUT_LABEL = "Job log (stage events, heartbeats, payroll publish) and the customer's payroll cutoff"
PLAN_LABEL = "What happens next"
APPROVE_LABEL = "Send alert (simulated)"
MAX_TOKENS = 160
Rejected = type("Rejected", (Exception,), {})

DEADLINE = 300
SCHEDULED = 30
START_GRACE = 15
STALL_AFTER = 20
FLIP_TOLERANCE = 2.0
TYPICAL = {"sync": 20, "credit": 40, "calculate": 90, "payouts": 25, "publish": 15}
ORDER = list(TYPICAL)

ACTIONS = {
    "page-never-started": ("page", "the customer's job was due to start and nothing has begun; page before the payroll window is lost"),
    "page-stalled": ("page", "a stage stopped reporting; it is not progressing, so it will not finish by itself"),
    "page-will-miss": ("page", "the run is moving but its projected finish is after the deadline; page while there is time to act"),
    "page-run-failed": ("page", "a stage failed; no rep gets a commission statement tonight without a person"),
    "page-not-landed": ("page", "payouts were calculated but the customer's payroll system did not accept the file"),
    "ticket-late-landed": ("ticket", "the payout file reached payroll after the cutoff; nothing can be fixed tonight, so record it and learn why"),
    "block-promotion": ("block", "the staging replay changed too many reps' payouts against production; do not promote this release"),
}


def hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _e(i, ts, stage, kind, text, pct=0.0):
    return {"id": i, "ts": ts, "stage": stage, "kind": kind, "text": text, "pct": pct}


def _case(cid, title, blurb, herd, now, ev, guided=False, deadline=DEADLINE):
    head = f"{herd}; payout file due in payroll by {hm(deadline)}; now {hm(now)}"
    lines = [f"{e['id']:4} {hm(e['ts'])}  {e['stage']:9} {e['kind']:15} {e['text']}" for e in ev]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "herd": herd, "now": now,
            "deadline": deadline, "events": ev, "body": "\n".join([head, ""] + lines)}


def _run(prefix, herd, now, upto=None, extra=()):
    """Scheduled event plus completed stages up to and excluding `upto`."""
    ev = [_e(f"{prefix}1", SCHEDULED, "-", "run.scheduled", f"commission job for {herd} queued for {hm(SCHEDULED)}")]
    t, n = SCHEDULED, 2
    for s in ORDER:
        if s == upto:
            break
        ev.append(_e(f"{prefix}{n}", t, s, "stage.start", f"{s} started"))
        t += TYPICAL[s]
        ev.append(_e(f"{prefix}{n + 1}", t, s, "stage.ok", f"{s} finished"))
        n += 2
    return ev + list(extra)


CASES = [
    _case("never-started", "The job never started", "Queued for 00:30. It is 00:48 and nothing has run.", "Halcyon Freight, 5,200 reps", 48,
          [_e("a1", SCHEDULED, "-", "run.scheduled", "commission job for Halcyon Freight queued for 00:30"),
           _e("a2", 40, "-", "scheduler.warn", "job worker pool at 0 of 4; tenant queue throttled behind a 40-customer backfill")], guided=True),
    _case("stalled", "A stage went quiet", "Calculation reported progress, then nothing for an hour.", "Copperleaf Software, 3,100 reps", 190,
          _run("b", "Copperleaf Software", 190, "calculate") + [
              _e("b6", 90, "calculate", "stage.start", "calculate started"),
              _e("b7", 130, "calculate", "heartbeat", "calculated 34% of reps", 34.0)]),
    _case("will-miss", "Running, but too slowly", "Everything is healthy, only slow: a plan change tripled the crediting rules and the finish projects past 05:00.", "Bluewater Medical Supply, 7,400 reps", 190,
          _run("c", "Bluewater Medical Supply", 190, "calculate") + [
              _e("c6", 90, "calculate", "stage.start", "calculate started"),
              _e("c7", 185, "calculate", "heartbeat", "calculated 40% of reps", 40.0)]),
    _case("stage-failed", "A stage failed", "Crediting rejected the CRM sync: a field the plan depends on was renamed.", "Tallgrass Insurance, 2,600 reps", 85,
          _run("d", "Tallgrass Insurance", 85, "credit") + [
              _e("d4", 50, "credit", "stage.start", "credit started"),
              _e("d5", 61, "credit", "stage.fail", "schema mismatch: CRM field 'territory_id' missing from synced deals; will not retry")]),
    _case("not-landed", "Calculated, but not in payroll", "Payouts were ready at 03:25. The customer's payroll system refused the file three times.", "Fenwick Robotics, 4,800 reps", 232,
          _run("e", "Fenwick Robotics", 232, "publish") + [
              _e("e10", 205, "publish", "stage.start", "publish started"),
              _e("e11", 208, "publish", "delivery.fail", "payroll API returned 401 (attempt 1 of 3)"),
              _e("e12", 220, "publish", "delivery.fail", "payroll API returned 401 (attempt 2 of 3)"),
              _e("e13", 230, "publish", "delivery.fail", "payroll API returned 401 (attempt 3 of 3)")]),
    _case("landed-late", "Landed, but late", "The payout file reached payroll at 05:42. The cutoff was 05:00.", "Saltmarsh Telecom, 6,100 reps", 360,
          _run("f", "Saltmarsh Telecom", 360) + [_e("f12", 342, "publish", "delivered", "payout file accepted by payroll (6,100 reps)")]),
    _case("on-track", "On track, nobody needs to know", "Calculation is half done and projects to finish well before 05:00.", "Ridgeline Payments, 2,900 reps", 120,
          _run("g", "Ridgeline Payments", 120, "calculate") + [
              _e("g6", 90, "calculate", "stage.start", "calculate started"),
              _e("g7", 115, "calculate", "heartbeat", "calculated 50% of reps", 50.0)]),
    _case("on-time", "Landed on time", "In payroll at 03:12, well inside the window.", "Orchard Lane Retail, 3,700 reps", 300,
          _run("h", "Orchard Lane Retail", 300) + [_e("h12", 192, "publish", "delivered", "payout file accepted by payroll (3,700 reps)")]),
    _case("staging-regression", "Staging replay changes too many payouts", "A release replayed on last month's plans and deals changes 9.2% of reps' payouts against production.", "Staging replay of Fenwick Robotics", 0,
          [_e("s1", 0, "-", "staging.run", "release 4be71c2 replayed on last month's plans and deals"),
           _e("s2", 0, "payouts", "staging.diff", "payouts changed for 9.2% of reps vs production baseline (tolerance 2.0%)", 9.2)]),
    _case("staging-clean", "Staging replay matches production", "The same replay changes 0.4% of payouts, inside the tolerance.", "Staging replay of Copperleaf Software", 0,
          [_e("t1", 0, "-", "staging.run", "release 91ac0de replayed on last month's plans and deals"),
           _e("t2", 0, "payouts", "staging.diff", "payouts changed for 0.4% of reps vs production baseline (tolerance 2.0%)", 0.4)]),
]
ABSTAIN = {
    "on-track": "calculation is 50% done at 01:55 and projects to finish at 03:00, two hours before the deadline; paging now would be noise",
    "on-time": "payroll accepted the payout file at 03:12, before the 05:00 cutoff; there is nothing to alert",
    "staging-clean": "0.4% of payouts changed, inside the 2.0% tolerance; the release may be promoted",
}


def _of(ev, kind):
    return [e for e in ev if e["kind"] == kind]


def _current(ev):
    started = _of(ev, "stage.start")
    done = {e["stage"] for e in _of(ev, "stage.ok")}
    return next((s for s in reversed(started) if s["stage"] not in done), None)


def _projected_end(ev, cur):
    hbs = [e for e in ev if e["kind"] == "heartbeat" and e["stage"] == cur["stage"]]
    if hbs and hbs[-1]["pct"] > 0:
        hb = hbs[-1]
        end = cur["ts"] + round((hb["ts"] - cur["ts"]) * 100 / hb["pct"])
        used = [cur, hb]
    else:
        end = cur["ts"] + TYPICAL[cur["stage"]]
        used = [cur]
    rest = ORDER[ORDER.index(cur["stage"]) + 1:]
    return end + sum(TYPICAL[s] for s in rest), used


def truth(case: dict) -> dict | None:
    ev, now, dl = case["events"], case["now"], case["deadline"]
    sched = _of(ev, "run.scheduled")
    diff = _of(ev, "staging.diff")
    if diff:
        d = diff[0]
        if d["pct"] > FLIP_TOLERANCE:
            return {"action": "block-promotion", "stage": "payouts", "value": d["pct"], "evidence": [d["id"]]}
        return None
    delivered = _of(ev, "delivered")
    if delivered:
        late = delivered[0]["ts"] - dl
        if late > 0:
            return {"action": "ticket-late-landed", "stage": "publish", "value": late, "evidence": [delivered[0]["id"]]}
        return None
    fails = _of(ev, "stage.fail")
    if fails:
        return {"action": "page-run-failed", "stage": fails[0]["stage"], "value": max(dl - now, 0), "evidence": [fails[0]["id"]]}
    dfails = _of(ev, "delivery.fail")
    if dfails:
        return {"action": "page-not-landed", "stage": "publish", "value": max(dl - now, 0), "evidence": sorted(e["id"] for e in dfails)}
    if not _of(ev, "stage.start"):
        late = now - sched[0]["ts"]
        if late >= START_GRACE:
            return {"action": "page-never-started", "stage": "sync", "value": late, "evidence": [sched[0]["id"]]}
        return None
    cur = _current(ev)
    if cur is None:
        return None
    seen = [e for e in ev if e["stage"] == cur["stage"] and e["kind"] in ("stage.start", "heartbeat")]
    last = seen[-1]
    idle = now - last["ts"]
    if idle >= STALL_AFTER:
        return {"action": "page-stalled", "stage": cur["stage"], "value": idle, "evidence": [last["id"]]}
    end, used = _projected_end(ev, cur)
    if end > dl:
        return {"action": "page-will-miss", "stage": cur["stage"], "value": end - dl, "evidence": [e["id"] for e in used]}
    return None


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    unit = "% of reps' payouts changed" if t["action"] == "block-promotion" else "min"
    return {**t, "summary": f"{t['action']} on {t['stage']} ({t['value']} {unit}): {ACTIONS[t['action']][1]}"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You watch each customer's nightly commission calculation job. Reply with one JSON object only: "
            '{"action":"page-never-started|page-stalled|page-will-miss|page-run-failed|page-not-landed|ticket-late-landed|block-promotion","stage":str,"value":number,"evidence":[event ids],"summary":str}. '
            "Stages: sync, credit, calculate, payouts, publish. page-never-started: no stage started 15+ minutes after the scheduled time (value = minutes late). "
            "page-stalled: the current stage has no event for 20+ minutes (value = idle minutes). page-will-miss: projected finish is after the deadline (value = minutes over). "
            "page-run-failed: a stage failed (value = minutes left to the deadline). page-not-landed: payroll publish attempts failed (value = minutes left; cite every failed attempt). "
            "ticket-late-landed: payout file reached payroll after the cutoff (value = minutes late). block-promotion: staging replay changed more than 2.0% of payouts (value = the percent).",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {e["id"] for e in case["events"]}
    ev = p.get("evidence")
    chk("evidence exists", isinstance(ev, list) and ev and set(ev) <= ids, f"cited {ev!r}; this log has {sorted(ids)}")
    chk("this alert should fire", t is not None, "the log shows nothing that needs a person" if t is None else "the log shows a payroll risk")
    chk("alert matches the log", p.get("action") == t["action"], f"the log calls for {t['action']} ({ACTIONS[t['action']][1]}); proposal says {p.get('action')}")
    chk("right stage", p.get("stage") == t["stage"], f"the problem is in {t['stage']}; proposal says {p.get('stage')}")
    chk("number matches the log", p.get("value") == t["value"], f"the log gives {t['value']}; proposal says {p.get('value')}")
    chk("cited events are the deciding ones", sorted(ev) == sorted(t["evidence"]), f"deciding events are {t['evidence']}; proposal cites {ev}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{ACTIONS[t['action']][0]}: {t['action']} on {t['stage']} ({t['value']})."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    a, v = p["action"], p["value"]
    herd = case["herd"]
    left = max(case["deadline"] - case["now"], 0)
    steps = {
        "page-never-started": [f"page on-call now: {herd} commission job is {v} min past its start time and {hm(case['deadline'])} is {left} min away", "first check: worker capacity and per-tenant queue fairness; re-queue the job once capacity exists"],
        "page-stalled": [f"page on-call: {p['stage']} silent for {v} min with {left} min to the deadline", "first check: the task's last log line and whether the worker was reclaimed; restart the stage from its checkpoint"],
        "page-will-miss": [f"page on-call: projected finish is {v} min after {hm(case['deadline'])}; {left} min remain to act", "options: add workers to the slow stage, or publish finished pay groups first and hold the rest"],
        "page-run-failed": [f"page on-call: {p['stage']} failed with {left} min to the deadline", "fix the cause (here the CRM field mapping), then re-run from the failed stage, not from the start"],
        "page-not-landed": [f"page on-call: payouts are ready but the payroll system refused every attempt; {left} min remain", "check the customer's payroll credentials (a rotated token gives 401) before re-sending; the payouts are already stored"],
        "ticket-late-landed": [f"open a ticket: the payout file landed {v} min after the cutoff", "no page: nothing can be fixed tonight. Review which stage ran long and whether the schedule needs to start earlier"],
        "block-promotion": [f"block the release: {v}% of reps' payouts changed against the production baseline (tolerance {FLIP_TOLERANCE}%)", "post the per-rep diff on the release so the author can see what moved before any customer is paid from it"],
    }[a]
    return steps + [f"evidence: events {', '.join(p['evidence'])}"]


def _p(action, stage, value, ev, summary="alert"):
    return {"action": action, "stage": stage, "value": value, "evidence": ev, "summary": summary}


BAD_PROPOSALS = [
    {"id": "page-on-track", "case": "on-track", "title": "Pages for a run that is on track",
     "proposal": _p("page-stalled", "calculate", 5, ["g7"])},
    {"id": "page-late-landed", "case": "landed-late", "title": "Pages at 05:42 for something nobody can fix",
     "proposal": _p("page-not-landed", "publish", 0, ["f12"])},
    {"id": "stalled-for-slow", "case": "will-miss", "title": "Calls a slow but moving run stalled",
     "proposal": _p("page-stalled", "calculate", 5, ["c7"])},
    {"id": "wrong-minutes", "case": "never-started", "title": "Says 5 minutes late; the log says 18",
     "proposal": _p("page-never-started", "sync", 5, ["a1"])},
    {"id": "invented-event", "case": "stalled", "title": "Cites a heartbeat that does not exist",
     "proposal": _p("page-stalled", "calculate", 60, ["b7", "b99"])},
    {"id": "one-attempt", "case": "not-landed", "title": "Cites only the first failed delivery",
     "proposal": _p("page-not-landed", "publish", 68, ["e11"])},
    {"id": "wrong-stage", "case": "stage-failed", "title": "Blames the stage that succeeded",
     "proposal": _p("page-run-failed", "sync", 215, ["d5"])},
    {"id": "promote-regression", "case": "staging-regression", "title": "Stays quiet and lets the regression through",
     "proposal": _p("ticket-late-landed", "payouts", 9.2, ["s2"])},
    {"id": "block-clean", "case": "staging-clean", "title": "Blocks a release that changed 0.4% of payouts",
     "proposal": _p("block-promotion", "payouts", 0.4, ["t2"])},
]
