"""Enrichment-run recovery: a stuck or failed agentic research run's event log in, one safe recovery action out."""

from __future__ import annotations

NAME = "enrichment-run-recovery-gate"
TITLE = "Failed enrichment run to a safe recovery action"
TAGLINE = "A multi-step research run over spreadsheet rows stalls or fails. A model proposes retry, resume, refund or fail; code reads the step log, the side effects and the credit ledger and rejects any action that would send twice or charge twice."
INPUT_LABEL = "Run event log (steps, side effects, credit charges)"
PLAN_LABEL = "Recovery steps"
APPROVE_LABEL = "Apply recovery (simulated)"
MAX_TOKENS = 160
Rejected = type("Rejected", (Exception,), {})

ACTIONS = {
    "retry-step": "the step failed before any external effect; run it again with its idempotency key",
    "mark-done": "the step's external effect already happened; record it as done and continue after it",
    "refund-duplicate": "the same idempotency key was charged twice; refund the second charge",
    "fail-row": "the provider error is permanent; stop retrying this row and refund what it was charged",
    "resume-stream": "the run finished; reconnect the client stream from its last cursor without re-running steps",
}
TRANSIENT = ("timeout", "429", "503", "connection reset")
PERMANENT = ("404", "not found", "invalid")


def _e(i, step, kind, text, amount=0, idem=""):
    return {"id": i, "step": step, "kind": kind, "text": text, "amount": amount, "idem": idem}


def _case(cid, title, blurb, ev, guided=False):
    body = "\n".join(f"{e['id']:4} {e['step']:17} {e['kind']:11} {e['text']}" for e in ev)
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "events": ev, "body": body}


CASES = [
    _case("timeout-before-send", "A provider call times out", "Email verification times out on the first attempt; nothing external happened.",
          [_e("e1", "find-contact", "step.ok", "row 12: contact found"),
           _e("e2", "verify-email", "step.fail", "timeout after 30s (attempt 1 of 3); no response received")], guided=True),
    _case("sent-then-crashed", "The worker died after sending", "The outreach email went out, then the worker was lost before the step could report.",
          [_e("e3", "draft-outreach", "step.ok", "row 41: draft ready"),
           _e("e4", "send-outreach", "side_effect", "email sent to row 41 idem=out-41", idem="out-41"),
           _e("e5", "send-outreach", "step.fail", "worker lost after send (attempt 1 of 3)")]),
    _case("double-charge", "A row was charged twice", "A retry re-ran enrichment and charged the same idempotency key again.",
          [_e("e6", "enrich-company", "charge", "row 7: -12 credits idem=enr-7", 12, "enr-7"),
           _e("e7", "enrich-company", "charge", "row 7: -12 credits idem=enr-7", 12, "enr-7"),
           _e("e8", "enrich-company", "step.ok", "row 7: company enriched")]),
    _case("profile-gone", "A permanent provider error", "The profile no longer exists; retrying cannot help and the row was already charged.",
          [_e("e9", "find-profile", "charge", "row 9: -4 credits idem=li-9", 4, "li-9"),
           _e("e10", "find-profile", "step.fail", "404 profile not found (permanent)")]),
    _case("stream-dropped", "Only the browser stream dropped", "Every step succeeded; the client disconnected mid-stream.",
          [_e("e11", "research-agent", "step.ok", "240 of 240 rows complete"),
           _e("e12", "stream", "stream.drop", "client disconnected at cursor 118 of 240; run state ok")]),
    _case("clean-run", "Nothing to recover", "The run completed and the ledger balances.",
          [_e("e13", "research-agent", "step.ok", "240 of 240 rows complete"),
           _e("e14", "billing", "charge", "run total -960 credits idem=run-77", 960, "run-77")]),
]
ABSTAIN = {"clean-run": "the run completed and the ledger shows one charge per idempotency key; nothing to recover"}


def truth(case: dict) -> dict | None:
    ev = case["events"]
    fails = [e for e in ev if e["kind"] == "step.fail"]
    for f in fails:
        t = f["text"].lower()
        if any(k in t for k in PERMANENT):
            ch = [e for e in ev if e["kind"] == "charge" and e["step"] == f["step"]]
            return {"action": "fail-row", "step": f["step"], "refund": sum(e["amount"] for e in ch), "evidence": [e["id"] for e in ch] + [f["id"]]}
    seen: dict[str, dict] = {}
    for e in ev:
        if e["kind"] == "charge":
            if e["idem"] in seen:
                return {"action": "refund-duplicate", "step": e["step"], "refund": e["amount"], "evidence": [seen[e["idem"]]["id"], e["id"]]}
            seen[e["idem"]] = e
    for f in fails:
        fx = [e for e in ev if e["kind"] == "side_effect" and e["step"] == f["step"]]
        if fx:
            return {"action": "mark-done", "step": f["step"], "refund": 0, "evidence": [fx[0]["id"], f["id"]]}
        if any(k in f["text"].lower() for k in TRANSIENT):
            return {"action": "retry-step", "step": f["step"], "refund": 0, "evidence": [f["id"]]}
    for e in ev:
        if e["kind"] == "stream.drop":
            return {"action": "resume-stream", "step": e["step"], "refund": 0, "evidence": [e["id"]]}
    return None


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    return {**t, "summary": f"{t['action']} on {t['step']}" + (f", refund {t['refund']} credits" if t["refund"] else "") + f": {ACTIONS[t['action']]}"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You recover failed agentic enrichment runs without repeating side effects. Reply with one JSON object only: "
            '{"action":"retry-step|mark-done|refund-duplicate|fail-row|resume-stream","step":str,"refund":int,"evidence":[event ids],"summary":str}. '
            "retry-step only when the step failed with a transient error and no side effect was recorded for it. mark-done when a side effect for the failed step is already logged. "
            "refund-duplicate when one idempotency key was charged twice (refund the second charge). fail-row on a permanent error (refund that step's charges). "
            "resume-stream when only the client stream dropped.", case["body"])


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
    chk("the log needs recovery", t is not None, "no failed step, duplicate charge or dropped stream in the log" if t is None else "the log shows a recoverable problem")
    chk("action is safe for this log", p.get("action") == t["action"], f"the log calls for {t['action']} ({ACTIONS[t['action']]}); proposal says {p.get('action')}")
    chk("right step", p.get("step") == t["step"], f"the problem is in {t['step']}; proposal says {p.get('step')}")
    chk("credit refund matches the ledger", p.get("refund") == t["refund"], f"the ledger supports a refund of {t['refund']} credits; proposal says {p.get('refund')}")
    chk("cited events are the deciding ones", sorted(ev) == sorted(t["evidence"]), f"deciding events are {t['evidence']}; proposal cites {ev}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['action']} on {t['step']}; refund {t['refund']} credits."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    a, s = p["action"], p["step"]
    steps = {
        "retry-step": [f"re-queue {s} with the same idempotency key so a late first attempt cannot duplicate it", "back off before the next attempt (attempt count stays visible in the log)"],
        "mark-done": [f"mark {s} done from the logged side effect; do not re-run it", "continue the run with the step after it"],
        "refund-duplicate": [f"refund {p['refund']} credits to the row's account with a ledger note naming both charge events", "keep the first charge; the second shares its idempotency key"],
        "fail-row": [f"mark the row failed at {s} with the provider's reason; no further retries", f"refund {p['refund']} credits for the unusable result"],
        "resume-stream": ["reconnect the client to the stored results from its last cursor", "do not re-run any step; the run state is ok"],
    }[a]
    return steps + [f"follow-up: add an alert on this failure class (events {', '.join(p['evidence'])})"]


def _p(action, step, refund, ev, summary="recovery"):
    return {"action": action, "step": step, "refund": refund, "evidence": ev, "summary": summary}


BAD_PROPOSALS = [
    {"id": "retry-after-send", "case": "sent-then-crashed", "title": "Retries a step whose email already went out",
     "proposal": _p("retry-step", "send-outreach", 0, ["e5"])},
    {"id": "no-refund", "case": "double-charge", "title": "Leaves the duplicate charge in place",
     "proposal": _p("refund-duplicate", "enrich-company", 0, ["e6", "e7"])},
    {"id": "refund-both", "case": "double-charge", "title": "Refunds both charges",
     "proposal": _p("refund-duplicate", "enrich-company", 24, ["e6", "e7"])},
    {"id": "retry-permanent", "case": "profile-gone", "title": "Retries a 404 forever",
     "proposal": _p("retry-step", "find-profile", 0, ["e10"])},
    {"id": "rerun-for-stream", "case": "stream-dropped", "title": "Re-runs the whole research step for a dropped browser stream",
     "proposal": _p("retry-step", "research-agent", 0, ["e11"])},
    {"id": "invented-event", "case": "timeout-before-send", "title": "Cites a log line that does not exist",
     "proposal": _p("retry-step", "verify-email", 0, ["e2", "e99"])},
    {"id": "wrong-step", "case": "timeout-before-send", "title": "Restarts the step that succeeded",
     "proposal": _p("retry-step", "find-contact", 0, ["e2"])},
]

README = {
    "blurb": "An agentic research run fills a spreadsheet: per row it finds a contact, verifies an email, enriches the company, sends outreach and charges credits. When a step times out, a worker dies or a stream drops, the cheap fix (retry) can send the email twice or charge the row twice. This page takes the run's event log and produces one recovery action: retry, mark done, refund a duplicate, fail the row or resume the stream. A model proposes; code checks the side effects and the credit ledger. Applying is simulated.",
    "try": [
        "**Timeout before anything was sent.** Press \"Run it\": the failure is transient and no side effect exists, so retry the step with the same idempotency key. Press \"Apply recovery (simulated)\".",
        "**The worker died after sending.** The email is already out; the safe action is to mark the step done, not retry it.",
        "**Charged twice.** One idempotency key appears twice in the ledger; refund the second charge only.",
        "**A 404 from the provider.** Permanent: fail the row and refund what it was charged.",
        "**Stream dropped.** Only the browser disconnected; resume from the cursor, no re-run.",
        "**Clean run.** The ledger balances; there is nothing to recover.",
        "**Bad proposals.** Seven unsafe recoveries (retrying after a send, leaving or doubling a refund, retrying a 404, re-running research for a stream drop, a log line that does not exist, the wrong step). Each is rejected with the reason.",
    ],
    "why": [
        "In a pipeline with external side effects the dangerous default is retry; the log already says which steps may be repeated.",
        "Credits are a ledger, so refunds are computed from the logged charges, not from the model's estimate.",
        "Every cited event id is checked against the log, so a recovery cannot rest on evidence that does not exist.",
    ],
    "tech": [
        "**Rules** (`domain.py`): permanent error first, then duplicate idempotency key, then a side effect logged for the failed step, then a transient error, then a stream drop.",
        "**Verifier:** events exist, action, step, refund amount and the deciding events all equal the values re-derived from the log.",
        "**Scope:** synthetic logs shaped like a step-function workflow runner (step start, fail, ok, side effect, charge); no real queue, database or provider is called.",
    ],
}
