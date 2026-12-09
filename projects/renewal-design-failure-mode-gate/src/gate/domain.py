"""Design-review failure-mode gate: a service design doc in, a verified list of failure modes out."""

from __future__ import annotations

import re

NAME = "renewal-design-failure-mode-gate"
TITLE = "Failure-mode review gate for a subscription-renewal design"
TAGLINE = ("A design doc for a subscription-renewal service is reviewed before anyone builds it. A model lists the failure modes it sees; "
           "code re-derives every finding (rule and line) from written reliability rules and rejects a review that misses, invents or mislabels one.")
INPUT_LABEL = "Design doc under review (numbered lines)"
PLAN_LABEL = "Changes to request before build"
APPROVE_LABEL = "Send review (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

RULES = {
    "F1": "retries without backoff or a cap: a provider blip becomes a retry storm",
    "F2": "single-region dependency on the renewal path: a regional outage stops revenue",
    "F3": "migration or backfill with no rollback step",
    "F4": "rollout to every customer at once: no staged exposure, no abort point",
    "F5": "waits on an external call with no timeout: one slow provider pins every worker",
    "F6": "job can re-run with no idempotency key: a crash and replay charges twice",
}
FIX = {
    "F1": "retry with exponential backoff and jitter, cap the attempts, and park the rest in a dead-letter queue",
    "F2": "add a second region for the renewal path and rehearse the failover",
    "F3": "write the rollback (or a reversible expand/contract step) before the backfill runs",
    "F4": "ship behind a flag to 1%, then 10%, then all, with an error-budget abort",
    "F5": "set a timeout shorter than the worker lease and handle it as a retryable failure",
    "F6": "key every charge by (subscription, period) and make the provider call idempotent",
}


def _case(cid, title, blurb, src, guided=False):
    lines = src.strip("\n").split("\n")
    body = "\n".join(f"{i:>2}  {ln}" for i, ln in enumerate(lines, 1))
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "lines": lines, "body": body}


CASES = [
    _case("nightly-renewals", "Nightly renewals, retried on failure", "The core renewal job: it charges every due subscription and retries failures straight away.", """\
Renewal service design, v1
A nightly job selects subscriptions due for renewal.
For each one it calls the payment provider and waits for the reply.
On any failure the worker retries immediately, up to 10 times.
Successful charges write an invoice row and extend the term.""", guided=True),
    _case("region-and-backfill", "One region and a plan-column backfill", "A design that adds a plan tier: new column, backfill, and where the database lives.", """\
Plan tiers design
The primary database runs in a single region, with nightly snapshots.
We will backfill the new plan_tier column for all 4M subscriptions in one job.
Reads fall back to the old plan column during the transition.
Metrics: renewal success rate and p99 latency per provider."""),
    _case("big-bang-and-replay", "Monday launch and a dunning job that replays", "A launch plan and a dunning job that is restarted after crashes.", """\
Dunning v2 launch
The new dunning emails ship to all customers at once on Monday.
The dunning job re-runs from the start after a crash.
Each run sends the reminder and, for grace-period accounts, charges the stored card.
A dashboard tracks reminder opens."""),
    _case("safe-design", "A design that already handles these", "Backoff, a second region, staged rollout, timeouts and idempotency are all in the doc.", """\
Refund pipeline design
Provider calls use a 3 s timeout and retry with exponential backoff and jitter, 5 attempts, then a dead-letter queue.
The pipeline runs active-active in two regions.
Each refund is keyed by (order, attempt) so a replay is idempotent.
The rollout is behind a flag at 1%, 10%, 100% with an error-budget abort.
The schema change has an expand step and a documented rollback."""),
]
ABSTAIN = {"safe-design": "no rule fires: timeouts, backoff, two regions, idempotency, staged rollout and rollback are all present"}


def findings(case: dict) -> list[dict]:
    out = []
    for n, ln in enumerate(case["lines"], 1):
        low = ln.lower()
        if re.search(r"\bretr(y|ies)\b", low) and "backoff" not in low:
            out.append({"rule": "F1", "line": n})
        if "single region" in low:
            out.append({"rule": "F2", "line": n})
        if re.search(r"\b(migrat|backfill)", low) and "rollback" not in low:
            out.append({"rule": "F3", "line": n})
        if re.search(r"\ball (customers|accounts) at once", low):
            out.append({"rule": "F4", "line": n})
        if re.search(r"\bwaits? (for|on)\b", low) and "timeout" not in low:
            out.append({"rule": "F5", "line": n})
        if re.search(r"\bre-?runs?\b|\breplay", low) and "idempot" not in low:
            out.append({"rule": "F6", "line": n})
    return out


def verdict_of(fs: list[dict]) -> str:
    return "request_changes" if fs else "approve"


def deterministic(case: dict) -> dict | None:
    fs = findings(case)
    if not fs:
        return None
    names = ", ".join(sorted({f["rule"] for f in fs}))
    return {"verdict": verdict_of(fs), "findings": fs, "summary": f"{len(fs)} failure mode(s): {names}"}


def prompt(case: dict) -> tuple[str, str]:
    rules = " ".join(f"{k}={v}." for k, v in RULES.items())
    return ("You review a service design doc for failure modes against these rules. " + rules +
            ' Reply with one JSON object only: {"verdict":"approve|request_changes","findings":[{"rule":"F1","line":3}],"summary":str}.'
            " Any finding means request_changes; none means approve.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    truth = findings(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    fs = p.get("findings")
    n = len(case["lines"])
    chk("findings are well formed", isinstance(fs, list) and all(isinstance(f, dict) and f.get("rule") in RULES and isinstance(f.get("line"), int) for f in fs),
        "each finding is {rule: F1..F6, line: integer}")
    chk("cited lines exist", all(1 <= f["line"] <= n for f in fs), f"the doc has lines 1..{n}")
    got = sorted((f["rule"], f["line"]) for f in fs)
    want = sorted((f["rule"], f["line"]) for f in truth)
    chk("no invented findings", set(got) <= set(want), f"not found by the rules: {sorted(set(got) - set(want))}")
    chk("no missed findings", set(want) <= set(got), f"the rules also flag: {sorted(set(want) - set(got))}")
    chk("verdict follows the findings", p.get("verdict") == verdict_of(truth), f"the findings call for {verdict_of(truth)}; review says {p.get('verdict')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{verdict_of(truth)}: {len(truth)} failure mode(s) in {n} lines", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps = [f"line {f['line']} ({f['rule']}): {FIX[f['rule']]}" for f in sorted(p["findings"], key=lambda f: (f["line"], f["rule"]))]
    steps.append("add each failure mode to the game-day list so it is exercised before launch")
    steps.append("send the doc back to the author with these items as exit criteria for the design review")
    return steps


def _line(cid, needle):
    c = next(c for c in CASES if c["id"] == cid)
    return next(i for i, ln in enumerate(c["lines"], 1) if needle in ln)


BAD_PROPOSALS = [
    {"id": "approve-retry-storm", "case": "nightly-renewals", "title": "Approve a design that retries 10 times at once",
     "proposal": {"verdict": "approve", "findings": [], "summary": "looks reasonable"}},
    {"id": "wrong-line", "case": "nightly-renewals", "title": "Right failure mode, wrong line",
     "proposal": {"verdict": "request_changes", "findings": [{"rule": "F1", "line": 2}, {"rule": "F5", "line": 3}], "summary": "retries"}},
    {"id": "invented-finding", "case": "region-and-backfill", "title": "Reports a problem that is not there",
     "proposal": {"verdict": "request_changes", "findings": [{"rule": "F2", "line": 2}, {"rule": "F3", "line": 3}, {"rule": "F4", "line": 4}], "summary": "region, backfill, rollout"}},
    {"id": "miss-replay", "case": "big-bang-and-replay", "title": "Finds the Monday launch, misses the replay",
     "proposal": {"verdict": "request_changes", "findings": [{"rule": "F4", "line": 2}], "summary": "big bang"}},
    {"id": "false-approval", "case": "region-and-backfill", "title": "Waves through a backfill with no rollback",
     "proposal": {"verdict": "approve", "findings": [{"rule": "F2", "line": 2}, {"rule": "F3", "line": 3}], "summary": "minor"}},
]
