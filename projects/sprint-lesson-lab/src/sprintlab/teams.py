"""Demo Day readiness for teams of four or five fellows building, evaluating and deploying one AI system."""

from __future__ import annotations

REGRESSION = 0.03
MIN_COMMITS = 3

TEAMS = {
    "atlas": {
        "title": "Team Atlas: lease-document question answering", "days_to_demo_day": 9,
        "members": [("F1", 31), ("F2", 24), ("F3", 19), ("F4", 22)],
        "evals": [{"run": "r1", "mrr": 0.61, "hit_at_3": 0.72, "judge_pass": 0.58}, {"run": "r2", "mrr": 0.74, "hit_at_3": 0.83, "judge_pass": 0.69}, {"run": "r3", "mrr": 0.78, "hit_at_3": 0.86, "judge_pass": 0.74}],
        "checks": {"health_route": True, "deployed": True, "readme_try_it": True, "tests_in_ci": True, "answers_cite_sources": True},
    },
    "birch": {
        "title": "Team Birch: recipe-planning agent", "days_to_demo_day": 6,
        "members": [("F1", 40), ("F2", 2), ("F3", 27), ("F4", 18), ("F5", 21)],
        "evals": [{"run": "r1", "mrr": 0.58, "hit_at_3": 0.69, "judge_pass": 0.52}, {"run": "r2", "mrr": 0.71, "hit_at_3": 0.81, "judge_pass": 0.66}, {"run": "r3", "mrr": 0.72, "hit_at_3": 0.81, "judge_pass": 0.59}],
        "checks": {"health_route": True, "deployed": True, "readme_try_it": False, "tests_in_ci": True, "answers_cite_sources": True},
    },
    "cedar": {
        "title": "Team Cedar: clinic scheduling assistant", "days_to_demo_day": 3,
        "members": [("F1", 33), ("F2", 29), ("F3", 0), ("F4", 14)],
        "evals": [{"run": "r1", "mrr": 0.55, "hit_at_3": 0.7, "judge_pass": 0.5}],
        "checks": {"health_route": False, "deployed": False, "readme_try_it": False, "tests_in_ci": False, "answers_cite_sources": False},
    },
}
LABELS = {
    "health_route": "service answers /health", "deployed": "deployed at a public address", "readme_try_it": "README has a try-it path",
    "tests_in_ci": "tests run in CI", "answers_cite_sources": "answers cite their sources",
}


def review(team_id: str) -> dict:
    t = TEAMS[team_id]
    findings = []
    ev = t["evals"]
    if len(ev) < 2:
        findings.append({"rule": "one-eval-run", "severity": "block", "text": "Only one evaluation run exists, so nobody can tell whether a change helped. Run the eval after every change."})
    else:
        a, b = ev[-2], ev[-1]
        for m in ("mrr", "hit_at_3", "judge_pass"):
            if a[m] - b[m] > REGRESSION:
                findings.append({"rule": "eval-regression", "severity": "block", "text": f"{m} fell from {a[m]:.2f} to {b[m]:.2f} between {a['run']} and {b['run']}. Find the change that caused it before adding anything new."})
    for k, ok in t["checks"].items():
        if not ok:
            findings.append({"rule": k.replace("_", "-"), "severity": "block" if k in ("health_route", "deployed") else "warn", "text": f"Missing: {LABELS[k]}."})
    for name, commits in t["members"]:
        if commits < MIN_COMMITS:
            findings.append({"rule": "quiet-member", "severity": "warn", "text": f"{name} has {commits} commits this sprint; check in privately, they may be blocked or carrying a task nobody can see."})
    blocks = sum(1 for f in findings if f["severity"] == "block")
    verdict = "not ready" if blocks else ("ready with follow-ups" if findings else "ready")
    return {
        "id": team_id, "title": t["title"], "size": len(t["members"]), "days_to_demo_day": t["days_to_demo_day"], "members": [{"name": n, "commits": c} for n, c in t["members"]],
        "evals": ev, "checks": [{"id": k, "label": LABELS[k], "ok": v} for k, v in t["checks"].items()], "findings": findings, "blocking": blocks, "verdict": verdict,
        "next_session": (findings[0]["text"] if findings else "Rehearse the three-minute demo and the questions the panel will ask."),
    }


def facts(r: dict) -> tuple[str, str]:
    if not r["findings"]:
        t = f"{r['title']}: all checks pass with {r['days_to_demo_day']} days to Demo Day; rehearse the demo."
        return t, t
    rules = ", ".join(dict.fromkeys(f["rule"] for f in r["findings"]))
    first = r["next_session"]
    facts_ = f"{r['title']}: {r['verdict']} with {r['blocking']} blocking findings and {len(r['findings']) - r['blocking']} warnings ({rules}), {r['days_to_demo_day']} days to Demo Day. First: {first}"
    template = f"{r['verdict'].capitalize()}, {r['days_to_demo_day']} days to Demo Day. Start with: {first}"
    return facts_, template
