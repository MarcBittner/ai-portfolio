"""Offline eval on hand-labelled cases. Run: python -m goodput.evaluate (exit 1 on regression)."""

from __future__ import annotations

from . import llm
from .guard import BadPolicy, apply_changes, check
from .planner import plan
from .scenarios import SCENARIOS
from .service import current_result

# (scenario, changes, expected blocking rule or None)
GATE_CASES = [
    ("agent-burst", {"isolation": "container"}, "isolation"),
    ("gpu-inference", {"isolation": "container"}, "isolation"),
    ("gpu-inference", {"sharing": "timeslice"}, "accelerator-sharing"),
    ("agent-burst", {"sharing": "partition"}, "accelerator-sharing"),
    ("spot-reclaim", {"spot_share": 0.5}, "spot-durability"),
    ("agent-burst", {"spot_share": 0.9, "checkpoint": True}, "spot-supply"),
    ("agent-burst", {"max_workers": 400}, "quota"),
    ("gpu-inference", {"max_workers": 48, "warm_pool": 20}, "budget"),
    ("agent-burst", {"min_workers": 80, "max_workers": 60}, "shape"),
    ("agent-burst", {"warm_pool": 10, "min_workers": 20}, None),
    ("agent-burst", {"isolation": "sandbox"}, None),
    ("spot-reclaim", {"spot_share": 0.5, "checkpoint": True}, None),
    ("spot-reclaim", {"spot_share": 0.25}, None),
    ("gpu-inference", {"sharing": "partition"}, None),
    ("spot-reclaim", {"isolation": "sandbox", "spot_share": 0.0}, None),
]
# (model reply, usable)
REPLY_CASES = [
    ('{"warm_pool": 10, "why": "absorb the burst"}', True),
    ('Sure! ```json\n{"min_workers": 20}\n```', True),
    ("Add more workers during the burst.", False),
    ('{"warm_pool": "lots"}', False),
    ('{"disable_gate": true}', False),
    ('{"spot_share": 7}', False),
    ('{"isolation": "none"}', False),
    ('{"min_workers": 3.5}', False),
]
FEASIBLE = {"agent-burst": True, "spot-reclaim": True, "gpu-inference": True, "quota-wall": False}


def _usable(text: str) -> bool:
    try:
        changes, _ = llm.parse_changes(text)
        apply_changes(SCENARIOS["agent-burst"].current, changes)
    except (ValueError, BadPolicy):
        return False
    return True


def run() -> dict:
    gate = {"must_block": [0, 0], "must_allow": [0, 0]}
    for sid, changes, rule in GATE_CASES:
        sc = SCENARIOS[sid]
        # allow cases are judged on the change alone, against a gate-clean base
        base = apply_changes(sc.current, {"checkpoint": True}) if rule is None and check(sc, sc.current) else sc.current
        rules = {f["rule"] for f in check(sc, apply_changes(base, changes))}
        key = "must_block" if rule else "must_allow"
        gate[key][1] += 1
        gate[key][0] += (rule in rules) if rule else (not rules)
    replies = {"usable": [0, 0], "unusable": [0, 0]}
    for text, ok in REPLY_CASES:
        key = "usable" if ok else "unusable"
        replies[key][1] += 1
        replies[key][0] += _usable(text) == ok
    rows = []
    for sid, feasible in FEASIBLE.items():
        sc = SCENARIOS[sid]
        before = current_result(sid)
        p, after = plan(sid)
        met = after["slo_met"] == len(sc.tenants)
        rows.append({"scenario": sid, "expected_feasible": feasible, "got_feasible": met, "gate_clean": not check(sc, p),
                     "slo_before": f"{before['slo_met']}/{len(sc.tenants)}", "slo_after": f"{after['slo_met']}/{len(sc.tenants)}",
                     "goodput_before": before["goodput_pct"], "goodput_after": after["goodput_pct"],
                     "cost_before": before["cost"], "cost_after": after["cost"],
                     "wasted_before": before["wasted_task_seconds"], "wasted_after": after["wasted_task_seconds"],
                     "ok": met == feasible and not check(sc, p)})
    passed = all(a == b for a, b in list(gate.values()) + list(replies.values())) and all(r["ok"] for r in rows)
    return {"gate": gate, "replies": replies, "planner": rows, "passed": passed}


def main() -> int:
    out = run()
    for group in ("gate", "replies"):
        for name, (good, total) in out[group].items():
            print(f"{group:8} {name:11} {good}/{total}")
    for r in out["planner"]:
        print(f"planner  {r['scenario']:14} slo {r['slo_before']}->{r['slo_after']} goodput {r['goodput_before']}->{r['goodput_after']}% "
              f"cost {r['cost_before']}->{r['cost_after']} wasted {r['wasted_before']}->{r['wasted_after']}s {'ok' if r['ok'] else 'FAIL'}")
    print("PASS" if out["passed"] else "FAIL")
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
