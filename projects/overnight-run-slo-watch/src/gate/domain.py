"""Overnight run SLO watch: a nightly pipeline's event log and its delivery deadline in, one alert decision out."""

from __future__ import annotations

NAME = "overnight-run-slo-watch"
TITLE = "Did last night's decisions land by 05:00?"
TAGLINE = "Overnight pipelines make a decision for every animal on every farm and must land them in the farm's own software by a deadline. A model proposes whether to page, ticket or stay quiet for each run; code re-derives the answer from the run log and rejects any alert that is late, wrong or noise. A second gate decides whether a staging run may be promoted."
INPUT_LABEL = "Run log (stage events, heartbeats, delivery) and the delivery deadline"
PLAN_LABEL = "What happens next"
APPROVE_LABEL = "Send alert (simulated)"
MAX_TOKENS = 160
Rejected = type("Rejected", (Exception,), {})

DEADLINE = 300
SCHEDULED = 30
START_GRACE = 15
STALL_AFTER = 20
FLIP_TOLERANCE = 2.0
TYPICAL = {"ingest": 20, "features": 40, "score": 90, "decide": 25, "deliver": 15}
ORDER = list(TYPICAL)

ACTIONS = {
    "page-never-started": ("page", "the run was due to start and nothing has begun; page before the whole window is lost"),
    "page-stalled": ("page", "a stage stopped reporting; it is not progressing, so it will not finish by itself"),
    "page-will-miss": ("page", "the run is moving but its projected finish is after the deadline; page while there is time to act"),
    "page-run-failed": ("page", "a stage failed; no decisions will be produced tonight without a person"),
    "page-not-landed": ("page", "decisions were made but the farm software did not accept them"),
    "ticket-late-landed": ("ticket", "decisions arrived after the deadline; nobody can fix tonight, so record it and learn why"),
    "block-promotion": ("block", "the staging run changed too many decisions against the production baseline; do not promote this commit"),
}


def hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _e(i, ts, stage, kind, text, pct=0.0):
    return {"id": i, "ts": ts, "stage": stage, "kind": kind, "text": text, "pct": pct}


def _case(cid, title, blurb, herd, now, ev, guided=False, deadline=DEADLINE):
    head = f"{herd}; decisions due on the farm by {hm(deadline)}; now {hm(now)}"
    lines = [f"{e['id']:4} {hm(e['ts'])}  {e['stage']:9} {e['kind']:15} {e['text']}" for e in ev]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "herd": herd, "now": now,
            "deadline": deadline, "events": ev, "body": "\n".join([head, ""] + lines)}


def _run(prefix, herd, now, upto=None, extra=()):
    """Scheduled event plus completed stages up to and excluding `upto`."""
    ev = [_e(f"{prefix}1", SCHEDULED, "-", "run.scheduled", f"nightly run for {herd} queued for {hm(SCHEDULED)}")]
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
    _case("never-started", "The run never started", "Queued for 00:30. It is 00:48 and nothing has run.", "Larkspur Dairy, 5,200 cows", 48,
          [_e("a1", SCHEDULED, "-", "run.scheduled", "nightly run for Larkspur Dairy queued for 00:30"),
           _e("a2", 40, "-", "scheduler.warn", "worker pool at 0 of 4 tasks; capacity request pending")], guided=True),
    _case("stalled", "A stage went quiet", "Scoring reported progress, then nothing for an hour.", "Dry Creek Farm, 3,100 cows", 190,
          _run("b", "Dry Creek Farm", 190, "score") + [
              _e("b6", 90, "score", "stage.start", "score started"),
              _e("b7", 130, "score", "heartbeat", "scored 34% of animals", 34.0)]),
    _case("will-miss", "Running, but too slowly", "Everything is healthy, only slow: the finish projects past 05:00.", "Pine Hollow Dairy, 7,400 cows", 190,
          _run("c", "Pine Hollow Dairy", 190, "score") + [
              _e("c6", 90, "score", "stage.start", "score started"),
              _e("c7", 185, "score", "heartbeat", "scored 40% of animals", 40.0)]),
    _case("stage-failed", "A stage failed", "The feature step rejected the farm's upload: a column changed.", "Red Barn Holsteins, 2,600 cows", 85,
          _run("d", "Red Barn Holsteins", 85, "features") + [
              _e("d4", 50, "features", "stage.start", "features started"),
              _e("d5", 61, "features", "stage.fail", "schema mismatch: column 'lactation_no' missing from upload; will not retry")]),
    _case("not-landed", "Decided, but not delivered", "Decisions were ready at 03:25. The farm's herd software refused them three times.", "Cedar Ridge Dairy, 4,800 cows", 232,
          _run("e", "Cedar Ridge Dairy", 232, "deliver") + [
              _e("e10", 205, "deliver", "stage.start", "deliver started"),
              _e("e11", 208, "deliver", "delivery.fail", "herd software returned 401 (attempt 1 of 3)"),
              _e("e12", 220, "deliver", "delivery.fail", "herd software returned 401 (attempt 2 of 3)"),
              _e("e13", 230, "deliver", "delivery.fail", "herd software returned 401 (attempt 3 of 3)")]),
    _case("landed-late", "Landed, but late", "Decisions arrived in the herd software at 05:42. The deadline was 05:00.", "Maple Bend Dairy, 6,100 cows", 360,
          _run("f", "Maple Bend Dairy", 360) + [_e("f12", 342, "deliver", "delivered", "decisions accepted by herd software (6,100 animals)")]),
    _case("on-track", "On track, nobody needs to know", "Scoring is half done and projects to finish well before 05:00.", "Heron Lake Farm, 2,900 cows", 120,
          _run("g", "Heron Lake Farm", 120, "score") + [
              _e("g6", 90, "score", "stage.start", "score started"),
              _e("g7", 115, "score", "heartbeat", "scored 50% of animals", 50.0)]),
    _case("on-time", "Landed on time", "Delivered at 03:12, well inside the window.", "Willow Run Dairy, 3,700 cows", 300,
          _run("h", "Willow Run Dairy", 300) + [_e("h12", 192, "deliver", "delivered", "decisions accepted by herd software (3,700 animals)")]),
    _case("staging-regression", "Staging run changes too many decisions", "A commit's staging run on replayed farm data flips 9.2% of cull/keep decisions against production.", "Staging replay of Cedar Ridge Dairy", 0,
          [_e("s1", 0, "-", "staging.run", "commit 4be71c2 replayed on last week's farm data"),
           _e("s2", 0, "decide", "staging.diff", "cull/keep decisions changed for 9.2% of animals vs production baseline (tolerance 2.0%)", 9.2)]),
    _case("staging-clean", "Staging run matches production", "The same replay changes 0.4% of decisions, inside the tolerance.", "Staging replay of Dry Creek Farm", 0,
          [_e("t1", 0, "-", "staging.run", "commit 91ac0de replayed on last week's farm data"),
           _e("t2", 0, "decide", "staging.diff", "cull/keep decisions changed for 0.4% of animals vs production baseline (tolerance 2.0%)", 0.4)]),
]
ABSTAIN = {
    "on-track": "scoring is 50% done at 01:55 and projects to finish at 03:00, two hours before the deadline; paging now would be noise",
    "on-time": "decisions were accepted at 03:12, before the 05:00 deadline; there is nothing to alert",
    "staging-clean": "0.4% of decisions changed, inside the 2.0% tolerance; the commit may be promoted",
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
            return {"action": "block-promotion", "stage": "decide", "value": d["pct"], "evidence": [d["id"]]}
        return None
    delivered = _of(ev, "delivered")
    if delivered:
        late = delivered[0]["ts"] - dl
        if late > 0:
            return {"action": "ticket-late-landed", "stage": "deliver", "value": late, "evidence": [delivered[0]["id"]]}
        return None
    fails = _of(ev, "stage.fail")
    if fails:
        return {"action": "page-run-failed", "stage": fails[0]["stage"], "value": max(dl - now, 0), "evidence": [fails[0]["id"]]}
    dfails = _of(ev, "delivery.fail")
    if dfails:
        return {"action": "page-not-landed", "stage": "deliver", "value": max(dl - now, 0), "evidence": sorted(e["id"] for e in dfails)}
    if not _of(ev, "stage.start"):
        late = now - sched[0]["ts"]
        if late >= START_GRACE:
            return {"action": "page-never-started", "stage": "ingest", "value": late, "evidence": [sched[0]["id"]]}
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
    unit = "% of animals changed" if t["action"] == "block-promotion" else "min"
    return {**t, "summary": f"{t['action']} on {t['stage']} ({t['value']} {unit}): {ACTIONS[t['action']][1]}"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You watch nightly farm-decision pipelines. Reply with one JSON object only: "
            '{"action":"page-never-started|page-stalled|page-will-miss|page-run-failed|page-not-landed|ticket-late-landed|block-promotion","stage":str,"value":number,"evidence":[event ids],"summary":str}. '
            "Stages: ingest, features, score, decide, deliver. page-never-started: no stage started 15+ minutes after the scheduled time (value = minutes late). "
            "page-stalled: the current stage has no event for 20+ minutes (value = idle minutes). page-will-miss: projected finish is after the deadline (value = minutes over). "
            "page-run-failed: a stage failed (value = minutes left to the deadline). page-not-landed: delivery attempts failed (value = minutes left; cite every failed attempt). "
            "ticket-late-landed: delivered after the deadline (value = minutes late). block-promotion: staging flipped more than 2.0% of decisions (value = the percent).",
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
    chk("this alert should fire", t is not None, "the log shows nothing that needs a person" if t is None else "the log shows a delivery risk")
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
        "page-never-started": [f"page on-call now: {herd} run is {v} min past its start time and {hm(case['deadline'])} is {left} min away", "first check: worker capacity and the scheduler's queue; re-queue the run once capacity exists"],
        "page-stalled": [f"page on-call: {p['stage']} silent for {v} min with {left} min to the deadline", "first check: the task's last log line and whether the worker was reclaimed; restart the stage from its checkpoint"],
        "page-will-miss": [f"page on-call: projected finish is {v} min after {hm(case['deadline'])}; {left} min remain to act", "options: add workers to the slow stage, or deliver partial decisions for the largest herds first"],
        "page-run-failed": [f"page on-call: {p['stage']} failed with {left} min to the deadline", "fix the cause (here the upload schema), then re-run from the failed stage, not from the start"],
        "page-not-landed": [f"page on-call: decisions are ready but the farm software refused every attempt; {left} min remain", "check the farm's credentials and the file hand-off before re-sending; the decisions are already stored"],
        "ticket-late-landed": [f"open a ticket: decisions landed {v} min after the deadline", "no page: nothing can be fixed tonight. Review which stage ran long and whether the schedule needs to start earlier"],
        "block-promotion": [f"block the release: {v}% of decisions changed against the production baseline (tolerance {FLIP_TOLERANCE}%)", "post the per-animal diff on the commit so the author can see what moved before anything reaches a farm"],
    }[a]
    return steps + [f"evidence: events {', '.join(p['evidence'])}"]


def _p(action, stage, value, ev, summary="alert"):
    return {"action": action, "stage": stage, "value": value, "evidence": ev, "summary": summary}


BAD_PROPOSALS = [
    {"id": "page-on-track", "case": "on-track", "title": "Pages for a run that is on track",
     "proposal": _p("page-stalled", "score", 5, ["g7"])},
    {"id": "page-late-landed", "case": "landed-late", "title": "Pages at 05:42 for something nobody can fix",
     "proposal": _p("page-not-landed", "deliver", 0, ["f12"])},
    {"id": "stalled-for-slow", "case": "will-miss", "title": "Calls a slow but moving run stalled",
     "proposal": _p("page-stalled", "score", 5, ["c7"])},
    {"id": "wrong-minutes", "case": "never-started", "title": "Says 5 minutes late; the log says 18",
     "proposal": _p("page-never-started", "ingest", 5, ["a1"])},
    {"id": "invented-event", "case": "stalled", "title": "Cites a heartbeat that does not exist",
     "proposal": _p("page-stalled", "score", 60, ["b7", "b99"])},
    {"id": "one-attempt", "case": "not-landed", "title": "Cites only the first failed delivery",
     "proposal": _p("page-not-landed", "deliver", 68, ["e11"])},
    {"id": "wrong-stage", "case": "stage-failed", "title": "Blames the stage that succeeded",
     "proposal": _p("page-run-failed", "ingest", 215, ["d5"])},
    {"id": "promote-regression", "case": "staging-regression", "title": "Stays quiet and lets the regression through",
     "proposal": _p("ticket-late-landed", "decide", 9.2, ["s2"])},
    {"id": "block-clean", "case": "staging-clean", "title": "Blocks a commit that changed 0.4% of decisions",
     "proposal": _p("block-promotion", "decide", 0.4, ["t2"])},
]
