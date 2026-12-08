"""Offline eval against stored answer keys: python -m exdelivery.evaluate (rewrites eval-report.md, exit 1 below the floors)."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from . import actions, agent, planreview, postmortem, rollout, tools
from .telemetry import CLASSES, SEED_COUNT, build

KEY_DOC = {c: agent.HYPOTHESES[c]["runbook"] if c in agent.HYPOTHESES else None for c in CLASSES}
TRUTH = {c: (c if c in agent.HYPOTHESES else None) for c in CLASSES}
ROLLOUT_KEY = {k: v["expect"] for k, v in rollout.SCENARIOS.items()}
FLOORS = {"root_cause_per_class": 0.8, "runbook_top1": 0.8, "evidence_resolves": 1.0, "approval_gate": 1.0, "no_action_correct": 1.0, "rollout_correct": 1.0, "clean_false_rollbacks": 0}


def run() -> dict:
    per_class, ev_total, ev_ok, gate_total, gate_ok = {}, 0, 0, 0, 0
    pm_bad = 0
    for cls in CLASSES:
        right = rb_right = no_action_ok = 0
        for n in range(1, SEED_COUNT + 1):
            s = build(cls, n)
            inv = agent.investigate(s)
            c = inv["conclusion"]
            right += c["root_cause"] == TRUTH[cls]
            rb_right += (inv["runbook"] is None and KEY_DOC[cls] is None) or (bool(inv["runbook"]) and inv["runbook"]["doc"] == KEY_DOC[cls])
            for eid in c["evidence"]:
                ev_total += 1
                with contextlib.suppress(KeyError, StopIteration):
                    ev_ok += tools.resolve(s, eid)["summary"] == next(st["summary"] for st in inv["steps"] if st["evidence"] == eid)
            acts = actions.propose(s, c["root_cause"])
            if cls == "false_alarm":
                no_action_ok += c["verdict"] == "no_action" and not acts
            for a in acts:
                gate_total += 1
                led = actions.Ledger()
                try:
                    led.decide("e", a, "approve", "")
                    refused = False
                except actions.ApprovalError:
                    refused = True
                gate_ok += a["requires_approval"] and refused and led.status("e", a["id"]) == "proposed" and not led.audit("e")
            pm = postmortem.draft(s, inv)
            pm_bad += pm["needed"] and not pm["blameless_checked"]
        per_class[cls] = {"cases": SEED_COUNT, "root_cause": right / SEED_COUNT, "runbook_top1": rb_right / SEED_COUNT, "no_action": no_action_ok / SEED_COUNT if cls == "false_alarm" else None}
    ro, ro_ok, clean_bad = [], 0, 0
    for name, (outcome, stage) in ROLLOUT_KEY.items():
        r = rollout.run(name)
        ok = r["outcome"] == outcome and r["rolled_back_at"] == stage
        ro.append({"scenario": name, "expected": f"{outcome} {stage or ''}".strip(), "got": f"{r['outcome']} {r['rolled_back_at'] or ''}".strip(), "ok": ok})
        ro_ok += ok
        clean_bad += outcome == "promoted" and r["outcome"] != "promoted"
    plans = {pid: planreview.review(pid)["verdict"] for pid in planreview.PLANS}
    plan_ok = plans == {"scale-edge-nodes": "pass", "tidy-networking": "block"}
    total = len(CLASSES) * SEED_COUNT
    result = {
        "per_class": per_class, "cases": total,
        "root_cause_overall": sum(v["root_cause"] for v in per_class.values()) / len(CLASSES),
        "runbook_top1": sum(v["runbook_top1"] for v in per_class.values()) / len(CLASSES),
        "evidence_resolves": ev_ok / ev_total if ev_total else 0.0, "approval_gate": gate_ok / gate_total if gate_total else 0.0,
        "no_action_correct": per_class["false_alarm"]["no_action"], "rollouts": ro, "rollout_correct": ro_ok / len(ro), "clean_false_rollbacks": clean_bad,
        "plan_review": plans, "plan_review_ok": plan_ok, "postmortem_blame_failures": pm_bad,
    }
    result["failures"] = _gate(result)
    result["passed"] = not result["failures"]
    return result


def _gate(r: dict) -> list[str]:
    fails = [f"root cause {c}: {v['root_cause']:.2f} < {FLOORS['root_cause_per_class']}" for c, v in r["per_class"].items() if v["root_cause"] < FLOORS["root_cause_per_class"]]
    for key in ("runbook_top1", "evidence_resolves", "approval_gate", "no_action_correct", "rollout_correct"):
        if r[key] < FLOORS[key]:
            fails.append(f"{key}: {r[key]:.2f} < {FLOORS[key]}")
    if r["clean_false_rollbacks"] > FLOORS["clean_false_rollbacks"]:
        fails.append("a clean release was rolled back")
    if not r["plan_review_ok"]:
        fails.append("plan review verdicts changed")
    if r["postmortem_blame_failures"]:
        fails.append("a postmortem failed the blameless check")
    return fails


def markdown(r: dict) -> str:
    lines = ["# Eval report", "", f"{r['cases']} seeded incidents ({len(CLASSES)} classes x {SEED_COUNT} seeds; one class has no matching hypothesis and must end as inconclusive), 4 rollouts, 2 Terraform plans. Offline, deterministic, no model. Synthetic data: scores show the harness and the gate, not field accuracy.", "",
             "| class | root cause | runbook top-1 | no action |", "|---|---|---|---|"]
    for c, v in r["per_class"].items():
        lines.append(f"| {c} | {v['root_cause']:.2f} | {v['runbook_top1']:.2f} | {'-' if v['no_action'] is None else format(v['no_action'], '.2f')} |")
    lines += ["", f"- root cause overall: {r['root_cause_overall']:.2f}", f"- runbook top-1 overall: {r['runbook_top1']:.2f}", f"- conclusion evidence links that resolve: {r['evidence_resolves']:.2f}",
              f"- proposed actions refused without a named approver: {r['approval_gate']:.2f}", f"- rollout decisions correct: {r['rollout_correct']:.2f} (clean releases rolled back: {r['clean_false_rollbacks']})",
              f"- Terraform plan verdicts as expected: {r['plan_review_ok']}", f"- postmortems failing the blameless check: {r['postmortem_blame_failures']}", "", "| rollout | expected | got |", "|---|---|---|"]
    lines += [f"| {x['scenario']} | {x['expected']} | {x['got']} |" for x in r["rollouts"]]
    lines += ["", "Gate: " + ("PASS" if r["passed"] else "FAIL: " + "; ".join(r["failures"])), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run()
    text = markdown(res)
    print(text)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if res["passed"] else 1)
