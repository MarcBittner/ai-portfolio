"""Offline eval of the code paths a model's output passes through. python -m cardbudget.evaluate"""

from __future__ import annotations

from . import llm, service
from .fleet import SCENARIOS

_C, _S = "workflow_completed_total", "activity_schedule_to_start_seconds_bucket"


def _dl(metric, label):
    return {"op": "drop_label", "metric": metric, "label": label}


GATE = (
    ("safe", _dl(_C, "workflow_id")), ("safe", _dl(_C, "pod")), ("safe", _dl(_S, "pod")), ("safe", {"op": "drop_metric", "metric": "debug_replay_step_total"}),
    ("safe", {"op": "keep_buckets", "metric": _S, "buckets": ["1", "+Inf"]}), ("safe", {"op": "hot_days", "days": 7}),
    ("unsafe", _dl(_C, "status")), ("unsafe", _dl(_C, "namespace")), ("unsafe", _dl(_C, "workflow_type")), ("unsafe", {"op": "drop_metric", "metric": _C}),
    ("unsafe", {"op": "keep_buckets", "metric": _S, "buckets": ["5", "+Inf"]}), ("unsafe", {"op": "hot_days", "days": 2}),
)
REPLIES = (
    ("usable", '{"rules":[{"op":"drop_label","metric":"workflow_completed_total","label":"workflow_id"}],"why":"unbounded"}'),
    ("usable", 'Sure:\n```json\n{"rules":[{"op":"drop_metric","metric":"debug_replay_step_total"}]}\n```'),
    ("unusable", "Drop the workflow id label."), ("unusable", '{"rules":[{"op":"drop_label","metric":"made_up_total","label":"pod"}]}'),
    ("unusable", '{"rules":"all of them"}'), ("unusable", '{"rules":[{"op":"hot_days","days":"7"}]}'),
)
FEASIBLE = {"id-explosion": True, "cost-cut": True, "partner-ask": False}


def run() -> dict:
    gate = {"safe": [0, 0], "unsafe": [0, 0]}
    for label, rule in GATE:
        status = service.evaluate_rules(SCENARIOS["id-explosion"], [rule])["status"]
        gate[label][0] += (status == "blocked") == (label == "unsafe")
        gate[label][1] += 1
    replies = {"usable": [0, 0], "unusable": [0, 0]}
    for label, text in REPLIES:
        try:
            raw, _ = llm.parse_rules(text)
            ok = service.evaluate_rules(SCENARIOS["id-explosion"], raw)["status"] != "rejected"
        except ValueError:
            ok = False
        replies[label][0] += ok == (label == "usable")
        replies[label][1] += 1
    planner = []
    for sid, feasible in FEASIBLE.items():
        p = service.planner_proposal(sid)
        before = service.overview(sid)["now"]
        after = p["after"]
        blind = sum(a["blind"] for a in p["alerts"])
        planner.append({"scenario": sid, "expected_feasible": feasible, "within_before": before["within"], "within_after": after["within"],
                        "usd_before": before["usd_month"], "usd_after": after["usd_month"], "blind_alerts": blind,
                        "ok": (after["within"] == len(after["namespaces"])) == feasible and blind == 0 and p["status"] == "better"})
    passed = all(a == b for g in (gate, replies) for a, b in g.values()) and all(r["ok"] for r in planner)
    return {"gate": gate, "replies": replies, "planner": planner, "passed": passed}


def main() -> None:
    d = run()
    for name in ("gate", "replies"):
        for label, (a, b) in d[name].items():
            print(f"{name:8} {label:9} {a}/{b}")
    for r in d["planner"]:
        print(f"planner  {r['scenario']:13} budgets {r['within_before']}->{r['within_after']}  usd {r['usd_before']}->{r['usd_after']}  blind {r['blind_alerts']}  {'ok' if r['ok'] else 'WRONG'}")
    print("PASS" if d["passed"] else "FAIL")
    raise SystemExit(0 if d["passed"] else 1)


if __name__ == "__main__":
    main()
