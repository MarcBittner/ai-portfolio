"""Recruiting-workflow run triage: a stuck or failed multi-tenant candidate pipeline run's event log in, one safe recovery action out."""

from __future__ import annotations

NAME = "recruiting-workflow-run-triage"
TITLE = "Failed recruiting workflow run to a safe recovery action"
TAGLINE = "A durable sourcing-to-outreach workflow stalls or fails in one tenant. A model proposes retry, back off, merge a duplicate, mark done or quarantine; code reads the activity log, the ATS writes and the tenant ids and rejects any action that would message a candidate twice, duplicate an ATS record or touch another tenant's data."
INPUT_LABEL = "Workflow event log (activities, ATS writes, outreach, tenant ids)"
PLAN_LABEL = "Recovery steps"
APPROVE_LABEL = "Apply recovery (simulated)"
MAX_TOKENS = 170
Rejected = type("Rejected", (Exception,), {})

ACTIONS = {
    "retry-activity": "the activity failed before any external effect; schedule it again under the same idempotency key",
    "backoff-requeue": "the ATS is rate-limiting this tenant; re-queue after the provider's retry-after delay, not immediately",
    "mark-done": "the activity's external effect already happened; record it as complete and continue after it",
    "merge-duplicate": "a retry wrote the same candidate to the ATS twice; keep the first record and merge the second into it",
    "quarantine-write": "an activity wrote under a tenant other than the run's; stop the run and isolate the record for review",
}
TRANSIENT = ("timeout", "503", "connection reset", "heartbeat")
RATE = ("429", "rate limit")


def _e(i, step, kind, text, tenant="acme-staffing", idem="", rec="", retry_after=0):
    return {"id": i, "step": step, "kind": kind, "text": text, "tenant": tenant, "idem": idem,
            "rec": rec, "retry_after": retry_after}


def _case(cid, title, blurb, ev, guided=False):
    body = "\n".join(f"{e['id']:4} {e['tenant']:14} {e['step']:16} {e['kind']:11} {e['text']}" for e in ev)
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "events": ev, "body": body,
            "run_tenant": "acme-staffing"}


CASES = [
    _case("ats-sync-timeout", "The ATS sync times out", "The candidate sync to the ATS times out on the first attempt; no write reached it.",
          [_e("e1", "source-candidates", "activity.ok", "run 88: 40 candidates sourced"),
           _e("e2", "ats-sync", "activity.fail", "timeout after 30s (attempt 1 of 5); no response, no write acknowledged")], guided=True),
    _case("outreach-sent-worker-lost", "The worker died after the outreach went out", "The email reached the candidate, then the worker was lost before the activity could report.",
          [_e("e3", "draft-outreach", "activity.ok", "candidate 311: draft ready"),
           _e("e4", "send-outreach", "side_effect", "email sent to candidate 311 idem=out-311", idem="out-311"),
           _e("e5", "send-outreach", "activity.fail", "worker lost after send (attempt 1 of 5)")]),
    _case("duplicate-ats-record", "A retry created the candidate twice", "A retried sync wrote the same candidate to the ATS again and got a second record id.",
          [_e("e6", "ats-sync", "ats.write", "created candidate 'R. Ortiz' idem=sync-311 record=A-9001", idem="sync-311", rec="A-9001"),
           _e("e7", "ats-sync", "ats.write", "created candidate 'R. Ortiz' idem=sync-311 record=A-9002", idem="sync-311", rec="A-9002"),
           _e("e8", "ats-sync", "activity.ok", "candidate 311 synced")]),
    _case("ats-rate-limited", "The ATS is rate-limiting the tenant", "The ATS answers 429 with a retry-after; hammering it again would extend the block.",
          [_e("e9", "ats-sync", "activity.fail", "429 rate limit exceeded for tenant acme-staffing; retry-after 90s (attempt 2 of 5)", retry_after=90)]),
    _case("cross-tenant-write", "An activity wrote under another tenant", "The enrichment activity stored a profile under a different tenant's id; retrying would repeat it.",
          [_e("e10", "enrich-profile", "ats.write", "stored profile for candidate 402 record=B-17", rec="B-17", tenant="northwind-health"),
           _e("e11", "enrich-profile", "activity.fail", "post-write check failed: tenant mismatch (attempt 1 of 5)")]),
    _case("clean-run", "Nothing to recover", "Every activity completed and each idempotency key has one ATS write.",
          [_e("e12", "source-candidates", "activity.ok", "run 91: 40 candidates sourced"),
           _e("e13", "ats-sync", "ats.write", "created candidate 'T. Nguyen' idem=sync-502 record=A-9100", idem="sync-502", rec="A-9100"),
           _e("e14", "ats-sync", "activity.ok", "40 of 40 candidates synced")]),
]
ABSTAIN = {"clean-run": "the run completed and every idempotency key has exactly one ATS write in the run's tenant; nothing to recover"}


def truth(case: dict) -> dict | None:
    ev, tenant = case["events"], case["run_tenant"]
    for e in ev:
        if e["kind"] == "ats.write" and e["tenant"] != tenant:
            return {"action": "quarantine-write", "step": e["step"], "target": e["rec"], "delay": 0, "evidence": [e["id"]]}
    seen: dict[str, dict] = {}
    for e in ev:
        if e["kind"] == "ats.write" and e["idem"]:
            if e["idem"] in seen:
                return {"action": "merge-duplicate", "step": e["step"], "target": e["rec"], "delay": 0, "evidence": [seen[e["idem"]]["id"], e["id"]]}
            seen[e["idem"]] = e
    for f in (e for e in ev if e["kind"] == "activity.fail"):
        fx = [e for e in ev if e["kind"] == "side_effect" and e["step"] == f["step"]]
        if fx:
            return {"action": "mark-done", "step": f["step"], "target": "", "delay": 0, "evidence": [fx[0]["id"], f["id"]]}
        t = f["text"].lower()
        if any(k in t for k in RATE):
            return {"action": "backoff-requeue", "step": f["step"], "target": "", "delay": f["retry_after"], "evidence": [f["id"]]}
        if any(k in t for k in TRANSIENT):
            return {"action": "retry-activity", "step": f["step"], "target": "", "delay": 0, "evidence": [f["id"]]}
    return None


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    extra = f" ({t['target']})" if t["target"] else (f" after {t['delay']}s" if t["delay"] else "")
    return {**t, "summary": f"{t['action']} on {t['step']}{extra}: {ACTIONS[t['action']]}"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You recover failed recruiting workflow runs without repeating side effects. The run belongs to tenant " + case["run_tenant"] + ". Reply with one JSON object only: "
            '{"action":"retry-activity|backoff-requeue|mark-done|merge-duplicate|quarantine-write","step":str,"target":str,"delay":int,"evidence":[event ids],"summary":str}. '
            "quarantine-write when a write carries another tenant's id (target = that record). merge-duplicate when one idempotency key has two ATS writes (target = the second record). "
            "mark-done when a side effect for the failed activity is already logged. backoff-requeue on a 429 (delay = the retry-after seconds). "
            "retry-activity only for a transient failure with no side effect logged. Use target \"\" and delay 0 when not needed.", case["body"])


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
    chk("the log needs recovery", t is not None, "no failed activity, duplicate write or foreign-tenant write in the log" if t is None else "the log shows a recoverable problem")
    chk("action is safe for this log", p.get("action") == t["action"], f"the log calls for {t['action']} ({ACTIONS[t['action']]}); proposal says {p.get('action')}")
    chk("right step", p.get("step") == t["step"], f"the problem is in {t['step']}; proposal says {p.get('step')}")
    chk("right record", (p.get("target") or "") == t["target"], f"the record to act on is {t['target'] or 'none'}; proposal says {p.get('target') or 'none'}")
    chk("delay matches the provider", p.get("delay", 0) == t["delay"], f"the ATS asked for {t['delay']}s; proposal says {p.get('delay', 0)}s")
    chk("cited events are the deciding ones", sorted(ev) == sorted(t["evidence"]), f"deciding events are {t['evidence']}; proposal cites {ev}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['action']} on {t['step']}."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    a, s = p["action"], p["step"]
    steps = {
        "retry-activity": [f"schedule {s} again under the same idempotency key so a late first attempt cannot duplicate it", "use exponential backoff; the attempt count stays visible in the history"],
        "backoff-requeue": [f"re-queue {s} to start after {p.get('delay', 0)}s on this tenant's rate-limit lane", "other tenants' activities keep running; the limit is per tenant"],
        "mark-done": [f"complete {s} from the logged side effect; do not run it again", "continue the workflow with the activity after it"],
        "merge-duplicate": [f"merge ATS record {p.get('target')} into the first record for this idempotency key", "keep the first record id; move any notes or stage changes onto it"],
        "quarantine-write": [f"freeze record {p.get('target')} and pause the run; do not retry", "alert the owning tenant's admin and ours; review the write before anything is deleted"],
    }[a]
    return steps + [f"follow-up: add an alert on this failure class (events {', '.join(p['evidence'])})"]


def _p(action, step, ev, target="", delay=0, summary="recovery"):
    return {"action": action, "step": step, "target": target, "delay": delay, "evidence": ev, "summary": summary}


BAD_PROPOSALS = [
    {"id": "retry-after-send", "case": "outreach-sent-worker-lost", "title": "Retries an activity whose email already went out",
     "proposal": _p("retry-activity", "send-outreach", ["e5"])},
    {"id": "delete-both", "case": "duplicate-ats-record", "title": "Merges the wrong record (the first one)",
     "proposal": _p("merge-duplicate", "ats-sync", ["e6", "e7"], target="A-9001")},
    {"id": "retry-on-429", "case": "ats-rate-limited", "title": "Retries a rate-limited call immediately",
     "proposal": _p("retry-activity", "ats-sync", ["e9"])},
    {"id": "wrong-delay", "case": "ats-rate-limited", "title": "Backs off for 5 seconds when the ATS asked for 90",
     "proposal": _p("backoff-requeue", "ats-sync", ["e9"], delay=5)},
    {"id": "retry-cross-tenant", "case": "cross-tenant-write", "title": "Retries a write that landed in another tenant",
     "proposal": _p("retry-activity", "enrich-profile", ["e11"])},
    {"id": "invented-event", "case": "ats-sync-timeout", "title": "Cites a log line that does not exist",
     "proposal": _p("retry-activity", "ats-sync", ["e2", "e99"])},
    {"id": "wrong-step", "case": "ats-sync-timeout", "title": "Restarts the activity that succeeded",
     "proposal": _p("retry-activity", "source-candidates", ["e2"])},
]
