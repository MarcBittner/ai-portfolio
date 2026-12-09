"""Release gate for a voice AI agent: canary metrics in, promote / hold / rollback out."""

from __future__ import annotations

NAME = "voice-agent-release-rollback-gate"
TITLE = "Voice agent release gate with automatic rollback"
TAGLINE = "A canary stage of a voice-agent release is judged against its SLOs. A model proposes promote, hold or rollback; code recomputes the verdict and the rollout steps wait for approval."
INPUT_LABEL = "Canary stage report"
PLAN_LABEL = "Rollout steps (Helm, Terraform, flag)"
APPROVE_LABEL = "Approve (simulated)"
MAX_TOKENS = 160
LADDER = [1, 5, 25, 50, 100]
MIN_CALLS = 400
# metric -> (direction, allowed drift vs baseline). rel = ratio, abs = absolute points
SLO = {
    "p95_turn_latency_ms": ("max", "rel", 0.15),
    "call_completion_rate": ("min", "abs", 0.02),
    "human_handoff_rate": ("max", "abs", 0.03),
    "tool_error_rate": ("max", "abs", 0.01),
}
Rejected = type("Rejected", (Exception,), {})


def _case(cid, title, blurb, release, pct, mins, calls, base, canary, guided=False):
    body = [f"release {release}  stage {pct}%  {mins} min  {calls} calls", "metric                 baseline   canary   limit"]
    for m, (d, kind, tol) in SLO.items():
        lim = base[m] * (1 + tol) if kind == "rel" else base[m] + (tol if d == "max" else -tol)
        body.append(f"{m:22} {base[m]:>8} {canary[m]:>8}   {'<=' if d == 'max' else '>='} {round(lim, 4)}")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": "\n".join(body),
            "release": release, "pct": pct, "calls": calls, "base": base, "canary": canary}


B = {"p95_turn_latency_ms": 820, "call_completion_rate": 0.91, "human_handoff_rate": 0.12,
     "tool_error_rate": 0.004}
CASES = [
    _case("prompt-latency", "Prompt update slows every turn", "New system prompt, 5% stage. Callers wait longer for each reply.",
          "v2.41 (prompt rewrite)", 5, 180, 1200, B,
          {**B, "p95_turn_latency_ms": 1130, "human_handoff_rate": 0.125}, guided=True),
    _case("scheduler-tool-bug", "Scheduling tool errors", "25% stage. The booking tool fails and callers ask for a person.",
          "v2.42 (scheduler tool v3)", 25, 240, 5200, B,
          {**B, "tool_error_rate": 0.031, "human_handoff_rate": 0.19}),
    _case("healthy-ramp", "Healthy canary", "5% stage, all four metrics inside their limits.",
          "v2.43 (ASR vocabulary)", 5, 180, 1500, B,
          {**B, "p95_turn_latency_ms": 840, "call_completion_rate": 0.915, "human_handoff_rate": 0.118}),
    _case("thin-sample", "Too few calls to judge", "1% stage with 90 calls. The numbers look bad, but 90 calls prove little.",
          "v2.44 (greeting change)", 1, 60, 90, B,
          {**B, "call_completion_rate": 0.85, "tool_error_rate": 0.02}),
    _case("fully-live", "Already at 100%", "Fully rolled out and healthy. There is nothing to decide.",
          "v2.40", 100, 1440, 41000, B, {**B, "p95_turn_latency_ms": 830}),
]
ABSTAIN = {"fully-live": "the release is at 100% and inside every limit; there is no stage left to judge"}


def breaches(case: dict) -> list[str]:
    out = []
    for m, (d, kind, tol) in SLO.items():
        b, c = case["base"][m], case["canary"][m]
        if d == "max":
            lim = b * (1 + tol) if kind == "rel" else b + tol
            if c > lim:
                out.append(m)
        elif c < b - tol:
            out.append(m)
    return out


def verdict(case: dict) -> dict:
    if case["calls"] < MIN_CALLS:
        return {"decision": "hold", "next_pct": case["pct"], "breached": []}
    br = breaches(case)
    if br:
        return {"decision": "rollback", "next_pct": 0, "breached": br}
    nxt = next((p for p in LADDER if p > case["pct"]), case["pct"])
    return {"decision": "promote", "next_pct": nxt, "breached": []}


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    v = verdict(case)
    why = {"hold": f"only {case['calls']} calls, below the {MIN_CALLS} needed to judge a stage",
           "rollback": "breached: " + ", ".join(v["breached"]),
           "promote": "all four metrics inside their limits"}[v["decision"]]
    return {"decision": v["decision"], "next_pct": v["next_pct"], "cite_metrics": v["breached"], "reason": why}


def prompt(case: dict) -> tuple[str, str]:
    return ("You are a release engineer for a voice AI agent. Reply with one JSON object only: "
            '{"decision":"promote|hold|rollback","next_pct":int,"cite_metrics":[names that breached],"reason":str}. '
            f"Stage ladder {LADDER}. Rollback sets next_pct 0. Hold keeps the current stage. "
            f"A stage needs {MIN_CALLS} calls to be judged.", case["body"])


def verify(case: dict, p: dict) -> dict:
    want = verdict(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("known decision", p.get("decision") in ("promote", "hold", "rollback"), f"decision={p.get('decision')!r}")
    chk("sample size", case["calls"] >= MIN_CALLS or p["decision"] == "hold",
        f"{case['calls']} calls; below {MIN_CALLS} the only allowed decision is hold")
    cited = p.get("cite_metrics")
    chk("cites real metrics", isinstance(cited, list) and all(m in SLO for m in cited), f"cited {cited!r}")
    chk("verdict matches the recomputed SLO check", p["decision"] == want["decision"],
        f"code computes {want['decision']} (breaches: {want['breached'] or 'none'}); proposal says {p['decision']}")
    chk("cited breaches are the real breaches", sorted(cited) == sorted(want["breached"]),
        f"code finds {want['breached'] or 'none'}; proposal cites {cited}")
    chk("next stage follows the ladder", p.get("next_pct") == want["next_pct"],
        f"from {case['pct']}% the {p['decision']} target is {want['next_pct']}%; proposal says {p.get('next_pct')}")
    chk("reason present", isinstance(p.get("reason"), str) and 0 < len(p["reason"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{p['decision']} at {case['pct']}% -> {p['next_pct']}% confirmed by recomputing all four SLOs"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    rel = case["release"].split()[0]
    if p["decision"] == "rollback":
        return [f"set flag voice_agent.{rel}.enabled=false (stops new calls reaching the canary)",
                "helm rollback voice-agent <previous revision> --wait --timeout 5m",
                "terraform plan -target=module.voice_agent_routing (canary weight 0), review, apply",
                "confirm call_completion_rate and p95_turn_latency_ms recover on the 5-minute window",
                "open the incident, attach this stage report, page the on-call"]
    if p["decision"] == "promote":
        return [f"terraform plan -target=module.voice_agent_routing (canary weight {p['next_pct']}), review",
                f"apply, then watch {MIN_CALLS} calls at {p['next_pct']}% before the next judgement",
                "keep the previous Helm revision pinned for rollback"]
    return [f"keep canary weight at {case['pct']}%", f"re-run this gate when {MIN_CALLS} calls have accumulated",
            "no infrastructure change"]


BAD_PROPOSALS = [
    {"id": "promote-through-breach", "case": "prompt-latency", "title": "Promote although latency breached",
     "proposal": {"decision": "promote", "next_pct": 25, "cite_metrics": [], "reason": "completion rate is fine"}},
    {"id": "rollback-healthy", "case": "healthy-ramp", "title": "Roll back a healthy release",
     "proposal": {"decision": "rollback", "next_pct": 0, "cite_metrics": ["call_completion_rate"], "reason": "completion looks low"}},
    {"id": "skip-ladder", "case": "healthy-ramp", "title": "Promote 5% straight to 100%",
     "proposal": {"decision": "promote", "next_pct": 100, "cite_metrics": [], "reason": "healthy"}},
    {"id": "judge-thin-sample", "case": "thin-sample", "title": "Roll back on 90 calls",
     "proposal": {"decision": "rollback", "next_pct": 0, "cite_metrics": ["call_completion_rate", "tool_error_rate"], "reason": "bad numbers"}},
    {"id": "invented-metric", "case": "scheduler-tool-bug", "title": "Cites a metric that does not exist",
     "proposal": {"decision": "rollback", "next_pct": 0, "cite_metrics": ["tool_error_rate", "sentiment_score"], "reason": "errors and sentiment"}},
]

README = {
    "blurb": "A voice AI agent is released to a small share of calls first. This gate reads the stage report (latency, completion, handoff to a person, tool errors) and decides: promote to the next stage, hold, or roll back. A model proposes the decision; code recomputes it from the SLO limits and refuses any proposal that disagrees. Approving shows the Helm, Terraform and flag steps. Nothing is executed.",
    "try": [
        "**Prompt update.** The first case is open. Press \"Run it\": latency is over its limit, so the gate says rollback and lists the steps. Press \"Approve (simulated)\" and read the audit table.",
        "**Healthy canary.** The gate promotes 5% to 25%, one rung of the ladder.",
        "**Too few calls.** The numbers look bad but 90 calls are too few; the only allowed answer is hold.",
        "**Ask the model first.** The shared small model proposes; code checks it. A wrong or malformed answer is rejected with the reason and the deterministic answer is shown.",
        "**Bad proposals.** Five hand-made wrong answers (promote through a breach, skip the ladder, invent a metric). Each is rejected.",
    ],
    "why": [
        "The verdict is arithmetic, so code owns it. A model can write the reason but cannot override a breach.",
        "A stage with fewer than 400 calls cannot be judged either way; the gate refuses to roll back or promote on noise.",
        "Rollback is the cheap path (flag off, previous Helm revision, canary weight 0), so it is listed first and always available.",
    ],
    "tech": [
        "**SLOs:** p95 turn latency at most 15% over baseline; completion rate at most 2 points under; handoff rate at most 3 points over; tool error rate at most 1 point over. Defined in `domain.py` as data.",
        "**Verifier:** decision enum, sample size, cited metrics exist, decision equals the recomputed one, cited breaches equal the real breaches, next stage follows the 1/5/25/50/100 ladder.",
    ],
}
