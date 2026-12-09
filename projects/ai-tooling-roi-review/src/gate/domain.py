"""Keep, trial or retire each AI-assisted engineering workflow from measured cycle time, defects and cost."""

from __future__ import annotations

NAME = "ai-tooling-roi-review"
TITLE = "AI tooling ROI review"
TAGLINE = "Each AI-assisted workflow in an engineering org has before and after numbers for cycle time, escaped defects and cost. A model proposes keep, trial or retire per workflow; code recomputes the changes in integer percent and applies the rule."
INPUT_LABEL = "Per-workflow measurements, last quarter vs baseline"
PLAN_LABEL = "What the engineering lead does next"
APPROVE_LABEL = "Publish the decision to the team (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})


def _w(i, name, c0, c1, d0, d1, cost):
    return {"id": i, "name": name, "cycle_before": c0, "cycle_after": c1, "defects_before": d0, "defects_after": d1, "cost_per_change": cost}


def _case(cid, title, blurb, ws, guided=False):
    lines = [f"{w['id']}  {w['name']:24} cycle {w['cycle_before']}h -> {w['cycle_after']}h  escaped defects {w['defects_before']} -> {w['defects_after']}  AI cost per change ${w['cost_per_change']}" for w in ws]
    lines.append("rule: retire if escaped defects rose by more than 10 percent or cost per change is above $40; keep if cycle time fell by 15 percent or more; otherwise trial another quarter")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "ws": ws, "body": "\n".join(lines)}


CASES = [
    _case("q3-review", "Quarterly review, five workflows", "A small senior team measured five places where coding agents were tried.",
          [_w("w1", "agent code review", 30, 22, 20, 20, 6), _w("w2", "test generation", 40, 36, 20, 19, 9),
           _w("w3", "agent-written migrations", 50, 30, 10, 14, 12), _w("w4", "ticket-to-PR drafts", 28, 20, 25, 26, 55), _w("w5", "docs and changelogs", 10, 7, 2, 2, 2)], guided=True),
    _case("pricing-pipeline-team", "Pricing pipeline team", "The data team tried agents for pipeline checks and alert triage.",
          [_w("p1", "pipeline anomaly triage", 16, 9, 8, 7, 14), _w("p2", "alert rule drafting", 12, 11, 5, 5, 5)]),
    _case("only-winners", "Only clear wins", "Every workflow cut cycle time with no quality loss and low cost.",
          [_w("a1", "agent code review", 30, 20, 20, 18, 6), _w("a2", "docs and changelogs", 10, 7, 2, 2, 2)]),
]
ABSTAIN = {"only-winners": "every workflow already qualifies to keep; no change to the plan"}


def decide(w: dict) -> tuple[str, int, int]:
    cyc = (w["cycle_after"] - w["cycle_before"]) * 100 // w["cycle_before"]
    dfc = (w["defects_after"] - w["defects_before"]) * 100 // w["defects_before"]
    if dfc > 10 or w["cost_per_change"] > 40:
        return "retire", cyc, dfc
    if cyc <= -15:
        return "keep", cyc, dfc
    return "trial", cyc, dfc


def truth(case: dict) -> dict:
    out = {}
    for w in case["ws"]:
        d, cyc, dfc = decide(w)
        out[w["id"]] = {"decision": d, "cycle_pct": cyc, "defect_pct": dfc}
    return out


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if all(v["decision"] == "keep" for v in t.values()):
        return None
    return {"decisions": {k: v["decision"] for k, v in t.items()}, "cycle_pct": {k: v["cycle_pct"] for k, v in t.items()}}


def prompt(case: dict) -> tuple[str, str]:
    return ("You advise an engineering leader on which AI-assisted workflows to keep. Reply with one JSON object only: "
            '{"decisions":{workflow id: "keep"|"trial"|"retire"},"cycle_pct":{workflow id: integer percent change in cycle time, negative is faster, rounded down}}. '
            "Apply the rule in the data exactly; defect change is (after-before)*100/before rounded down.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    d, c = p.get("decisions"), p.get("cycle_pct")
    chk("every workflow decided", isinstance(d, dict) and set(d) == set(t), f"workflows {sorted(t)}; proposal covers {sorted(d) if isinstance(d, dict) else d!r}")
    chk("cycle-time change recomputed", isinstance(c, dict) and all(c.get(k) == v["cycle_pct"] for k, v in t.items()), "recomputed " + ", ".join(f"{k} {v['cycle_pct']}%" for k, v in t.items()) + f"; proposal says {c}")
    for k, v in t.items():
        chk(f"{k} decision", d[k] == v["decision"], f"cycle {v['cycle_pct']}%, defects {v['defect_pct']}% gives {v['decision']}; proposal says {d[k]}")
    n = {x: sum(1 for v in t.values() if v["decision"] == x) for x in ("keep", "trial", "retire")}
    return {"checks": checks, "summary": f"keep {n['keep']}, trial {n['trial']}, retire {n['retire']}"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = []
    names = {w["id"]: w["name"] for w in case["ws"]}
    for x, verb in (("retire", "retire the workflow and tell the team why"), ("trial", "run another quarter with the same measures"), ("keep", "keep it and write the playbook for other teams")):
        ids = [k for k, v in p["decisions"].items() if v == x]
        if ids:
            s.append(f"{verb}: {', '.join(names[i] for i in ids)}")
    s.append("publish the numbers and the rule in the written weekly update; engineers stay accountable for what they ship")
    return s


BAD_PROPOSALS = [
    {"id": "ignore-defects", "case": "q3-review", "title": "Keeps migrations that raised escaped defects",
     "proposal": {"decisions": {"w1": "keep", "w2": "trial", "w3": "keep", "w4": "retire", "w5": "keep"}, "cycle_pct": {"w1": -27, "w2": -10, "w3": -40, "w4": -29, "w5": -30}}},
    {"id": "ignore-cost", "case": "q3-review", "title": "Keeps the ticket-to-PR drafts at $55 a change",
     "proposal": {"decisions": {"w1": "keep", "w2": "trial", "w3": "retire", "w4": "keep", "w5": "keep"}, "cycle_pct": {"w1": -27, "w2": -10, "w3": -40, "w4": -29, "w5": -30}}},
    {"id": "wrong-percent", "case": "q3-review", "title": "Cycle time change miscalculated",
     "proposal": {"decisions": {"w1": "keep", "w2": "trial", "w3": "retire", "w4": "retire", "w5": "keep"}, "cycle_pct": {"w1": -25, "w2": -10, "w3": -40, "w4": -29, "w5": -30}}},
    {"id": "missing-workflow", "case": "pricing-pipeline-team", "title": "Skips a workflow",
     "proposal": {"decisions": {"p1": "keep"}, "cycle_pct": {"p1": -44}}},
    {"id": "keep-small-gain", "case": "pricing-pipeline-team", "title": "Keeps a workflow with a 9 percent gain",
     "proposal": {"decisions": {"p1": "keep", "p2": "keep"}, "cycle_pct": {"p1": -44, "p2": -9}}},
]

README = {
    "blurb": "Leading an engineering org through AI adoption means measuring where coding agents earn their keep and retiring the rest. This page reviews one quarter of measurements per workflow: cycle time, escaped defects and AI cost per change, each against a baseline. A model proposes keep, trial or retire for each workflow. Code recomputes the percent changes and applies the stated rule, and rejects any proposal that disagrees. Publishing the decision is simulated.",
    "try": [
        "**Quarterly review, five workflows.** Press \"Run it\": agent-written migrations are faster but raised escaped defects, and ticket-to-PR drafts cost $55 a change, so both are retired.",
        "**Pricing pipeline team.** One workflow is a clear keep; the other gained too little and stays on trial.",
        "**Only clear wins.** Nothing to change.",
        "**Bad proposals.** Five wrong decisions (defects ignored, cost ignored, a wrong percent, a missing workflow, a small gain kept). Each is rejected with the reason.",
    ],
    "why": [
        "The rule is written down and applied the same way to every workflow, so an engineer can argue with the rule instead of the verdict.",
        "Speed alone is never enough: defects and cost are checked first.",
        "The output is a short written update, which fits a remote, async team.",
    ],
    "tech": [
        "**Rule:** retire if escaped defects rose more than 10 percent or cost per change exceeds $40; keep if cycle time fell 15 percent or more; else trial.",
        "**Arithmetic:** integer percent, rounded toward minus infinity ((after - before) * 100 / before).",
        "**Verifier:** all workflows covered, cycle-time changes and each decision equal the recomputed values.",
    ],
}
