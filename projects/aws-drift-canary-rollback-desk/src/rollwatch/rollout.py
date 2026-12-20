from __future__ import annotations

import random

STEPS = [5, 25, 50, 100]
MIN_REQUESTS = 400

SCENARIOS = {
    "clean": {"label": "Clean release", "fault": None, "step": None},
    "errors": {"label": "Error spike appears at 25% traffic", "fault": "errors", "step": 25},
    "latency": {"label": "p95 latency regression at 50% traffic", "fault": "latency", "step": 50},
    "schema": {"label": "Errors after a one-way database migration", "fault": "errors", "step": 5, "oneway": True},
    "slow-leak": {"label": "Small error increase, too little traffic to prove it", "fault": "weak", "step": 5},
}
STRATEGIES = {"canary": "Canary: shift traffic in steps", "bluegreen": "Blue-green: flip all traffic after smoke checks"}

BASE_ERR = 0.004
BASE_P95 = 180.0
ERR_ABS = 0.010
P95_RATIO = 1.25


class RolloutError(ValueError):
    pass


def _window(rng: random.Random, share: int, fault: str | None, bad: bool, total: int = 6000) -> dict:
    n = max(int(total * share / 100), 1)
    err = BASE_ERR
    p95 = BASE_P95
    if bad and fault == "errors":
        err = 0.031
    elif bad and fault == "latency":
        p95 = 290.0
    elif bad and fault == "weak":
        err = 0.0068
    errors = sum(1 for _ in range(n) if rng.random() < err) if n <= 3000 else round(n * err * rng.uniform(0.97, 1.03))
    return {"requests": n, "errors": errors, "error_rate": round(errors / n, 4), "p95_ms": round(p95 * rng.uniform(0.97, 1.03), 1)}


def gate(canary: dict, base: dict) -> dict:
    checks = []
    enough = canary["requests"] >= MIN_REQUESTS
    d_err = canary["error_rate"] - base["error_rate"]
    ratio = canary["p95_ms"] / base["p95_ms"]
    checks.append({"name": "Enough traffic to judge", "ok": enough, "detail": f"{canary['requests']} requests, need {MIN_REQUESTS}"})
    checks.append({"name": "Error rate within 1.0 point of old version", "ok": d_err <= ERR_ABS, "detail": f"{canary['error_rate']*100:.2f}% vs {base['error_rate']*100:.2f}%"})
    checks.append({"name": "p95 latency within 1.25x of old version", "ok": ratio <= P95_RATIO, "detail": f"{canary['p95_ms']:.0f} ms vs {base['p95_ms']:.0f} ms ({ratio:.2f}x)"})
    breach = d_err > ERR_ABS or ratio > P95_RATIO
    if breach and enough:
        verdict = "rollback"
    elif not enough:
        verdict = "hold"
    else:
        verdict = "advance"
    return {"verdict": verdict, "checks": checks}


def run(strategy: str, scenario: str, seed: int = 7) -> dict:
    if strategy not in STRATEGIES:
        raise RolloutError("unknown strategy")
    if scenario not in SCENARIOS:
        raise RolloutError("unknown scenario")
    sc = SCENARIOS[scenario]
    rng = random.Random(f"{strategy}:{scenario}:{seed}")
    steps = STEPS if strategy == "canary" else [0, 100]
    timeline = []
    minute = 0
    outcome = "promoted"
    reached = 0
    for share in steps:
        minute += 4
        fault_live = sc["fault"] is not None and share >= (sc["step"] or 0)
        if share == 0:
            smoke = {"requests": 40, "errors": 0, "error_rate": 0.0, "p95_ms": BASE_P95}
            timeline.append({"minute": minute, "green_share": 0, "event": "Green deployed with no user traffic. Smoke checks pass.", "canary": smoke, "baseline": smoke, "gate": {"verdict": "advance", "checks": [{"name": "Smoke checks on green", "ok": True, "detail": "40 synthetic requests, 0 errors"}]}})
            continue
        base = _window(rng, 100 - share if strategy == "canary" else 100, None, False)
        can = _window(rng, share, sc["fault"], fault_live)
        if strategy == "bluegreen":
            can = _window(rng, 100, sc["fault"], fault_live, total=1500)
            base = {"requests": 1500, "errors": 6, "error_rate": 0.004, "p95_ms": BASE_P95}
        g = gate(can, base)
        verdict = g["verdict"]
        if verdict == "hold" and strategy == "canary" and share < 100:
            verdict = "advance"
            g["note"] = "Too little traffic at this step to prove a fault. The release keeps moving, and the next step has more traffic."
        entry = {"minute": minute, "green_share": share, "canary": can, "baseline": base, "gate": {"verdict": verdict, "checks": g["checks"], **({"note": g["note"]} if "note" in g else {})}}
        if verdict == "rollback":
            entry["event"] = f"Gate failed at {share}%. Traffic returned to blue."
            timeline.append(entry)
            outcome = "rolled-back"
            minute += 1
            timeline.append({"minute": minute, "green_share": 0, "event": "Rollback finished. Blue serves 100% again; green kept for inspection.", "gate": None})
            break
        reached = share
        entry["event"] = f"Gate passed at {share}%." if share < 100 else "Gate passed. Green is the new live version."
        timeline.append(entry)
    users = sum(t["canary"]["requests"] for t in timeline if t.get("canary") and t["gate"] and t["gate"]["verdict"] == "rollback")
    errs = sum(t["canary"]["errors"] for t in timeline if t.get("canary") and t["gate"] and t["gate"]["verdict"] == "rollback")
    failed_share = timeline[-2]["green_share"] if outcome == "rolled-back" else None
    res = {
        "strategy": strategy, "scenario": scenario, "label": sc["label"], "outcome": outcome, "timeline": timeline,
        "exposed_requests": users, "failed_requests": errs, "blast_radius_pct": failed_share, "reached": reached,
        "runbook": runbook(strategy, outcome, sc.get("oneway", False)),
        "manifest": manifest(strategy),
    }
    if outcome == "promoted" and sc["fault"] == "weak":
        res["warning"] = "Promoted, but the error rate was higher than the old version at 5% traffic. The sample was too small to block it; the dashboard alarm should watch this one."
    return res


def runbook(strategy: str, outcome: str, oneway: bool) -> list[str]:
    if outcome != "rolled-back":
        return ["No rollback needed. Keep the previous version for 30 minutes as the fast path back.", "Tag the release and record its change-failure result as success."]
    steps = ["Traffic weight set back to blue (automatic, no human step).", "Green pods or target group kept for inspection, scaled to zero after 24 hours.", "Incident ticket opened with the failing check and the step where it failed.", "Release counted as a failed change for the change-failure-rate report."]
    if oneway:
        steps.insert(1, "The database migration cannot be undone. Blue keeps working only because the migration was backward compatible for one release; ship a forward fix, never reverse the schema.")
    return steps


def manifest(strategy: str) -> str:
    if strategy == "canary":
        return """apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata: {name: orders-api}
spec:
  strategy:
    canary:
      analysis:
        templates: [{templateName: error-rate-and-p95}]
        startingStep: 1
      steps:
        - setWeight: 5
        - pause: {duration: 4m}
        - setWeight: 25
        - pause: {duration: 4m}
        - setWeight: 50
        - pause: {duration: 4m}
      abortScaleDownDelaySeconds: 86400"""
    return """resource "aws_lb_listener_rule" "orders" {
  listener_arn = aws_lb_listener.https.arn
  action {
    type = "forward"
    forward {
      target_group { arn = aws_lb_target_group.blue.arn  weight = var.blue_weight }
      target_group { arn = aws_lb_target_group.green.arn weight = 100 - var.blue_weight }
    }
  }
}
# rollback = apply with blue_weight = 100"""
