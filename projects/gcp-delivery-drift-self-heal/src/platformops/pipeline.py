from __future__ import annotations

from .catalog import SERVICES

SCENARIOS = {
    "clean": "A normal change: every gate passes and the release is promoted.",
    "failing-test": "A test fails: nothing is built or deployed.",
    "bad-release": "Tests pass but the new version breaks under real traffic: the gate reverses it automatically.",
}

STAGES = {
    "cloud-run": [
        ("lint", "ruff check", 14, False),
        ("test", "pytest -q", 62, False),
        ("build", "docker build and push to Artifact Registry", 71, False),
        ("deploy-no-traffic", "gcloud run deploy --no-traffic --tag candidate", 38, False),
        ("smoke", "GET /health on the candidate URL", 6, False),
        ("canary", "route 10% of traffic to the candidate for 5 minutes", 300, True),
        ("promote", "gcloud run services update-traffic --to-latest", 9, False),
    ],
    "vercel": [
        ("lint", "next lint", 18, False),
        ("typecheck", "tsc --noEmit", 31, False),
        ("test", "vitest run", 44, False),
        ("preview", "vercel deploy (preview)", 52, False),
        ("e2e", "playwright against the preview URL", 70, True),
        ("promote", "vercel promote", 8, False),
    ],
    "expo": [
        ("lint", "eslint", 16, False),
        ("typecheck", "tsc --noEmit", 27, False),
        ("test", "jest", 39, False),
        ("update-preview", "eas update --channel preview", 48, False),
        ("device-smoke", "launch on a device farm and open the first screen", 120, True),
        ("promote", "eas update --channel production", 12, False),
    ],
}

GATE_DETAIL = {
    "cloud-run": ("5xx 0.2% (limit 1%), p95 310 ms (limit 800 ms)", "5xx 6.4% (limit 1%), p95 2,900 ms (limit 800 ms)"),
    "vercel": ("12 of 12 flows passed", "checkout flow failed: 500 from /api/session"),
    "expo": ("cold start 1.9 s, no crash", "crash on launch, null session"),
}
ROLLBACK = {
    "cloud-run": "route 100% back to the previous revision",
    "vercel": "keep the previous production deployment, drop the preview",
    "expo": "leave the production channel on the previous update",
}


def service(sid: str) -> dict:
    for s in SERVICES:
        if s["id"] == sid:
            return s
    raise KeyError(sid)


def workflow_yaml(sid: str) -> str:
    s = service(sid)
    steps = STAGES[s["kind"]]
    lines = [f"name: deploy-{sid}", "on:", "  push:", "    branches: [main]", "    paths: ['" + sid + "/**']", "jobs:", "  release:", "    runs-on: ubuntu-latest",
             "    concurrency: deploy-" + sid, "    steps:", "      - uses: actions/checkout@v4"]
    for name, cmd, _, gate in steps:
        lines.append(f"      - name: {name}{' (gate)' if gate else ''}")
        lines.append(f"        run: {cmd}")
    lines.append("      - name: rollback on failure")
    lines.append("        if: failure()")
    lines.append(f"        run: {ROLLBACK[s['kind']]}")
    return "\n".join(lines) + "\n"


def run(sid: str, scenario: str) -> dict:
    s = service(sid)
    kind = s["kind"]
    good, bad = GATE_DETAIL[kind]
    out, failed, rolled_back = [], None, False
    for name, cmd, secs, gate in STAGES[kind]:
        if failed:
            out.append({"stage": name, "status": "skipped", "seconds": 0, "detail": "an earlier stage failed"})
            continue
        if scenario == "failing-test" and name == "test":
            failed = name
            out.append({"stage": name, "status": "failed", "seconds": secs // 2, "detail": "1 failed, 41 passed: test_retry_budget"})
        elif scenario == "bad-release" and gate:
            failed = name
            rolled_back = True
            out.append({"stage": name, "status": "failed", "seconds": secs, "detail": bad})
        else:
            out.append({"stage": name, "status": "passed", "seconds": secs, "detail": good if gate else cmd})
    if rolled_back:
        out.append({"stage": "rollback", "status": "passed", "seconds": 11, "detail": ROLLBACK[kind]})
    outcome = "promoted" if not failed else ("rolled back" if rolled_back else "stopped before deploy")
    return {"service": sid, "kind": kind, "stack": s["stack"], "scenario": scenario, "stages": out, "outcome": outcome, "seconds": sum(x["seconds"] for x in out)}
