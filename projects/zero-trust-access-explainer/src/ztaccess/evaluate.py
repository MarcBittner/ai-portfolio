"""Offline eval: labelled scenarios, each a customer plus injected faults with a hand-written expected outcome.

    python -m ztaccess.evaluate        # prints the report and writes eval-report.md
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

from . import data, engine

# (scenario, base customer, [(mutation, kwargs)], expected causes, expected verdict, expected ready)
SCENARIOS = [
    ("clean cloud customer", "brightloom", [], set(), "proceed", True),
    ("data-centre DNS gap", "kestrel", [], {"dns_unresolvable"}, "proceed_after_fix", False),
    ("shared kiosks and multicast", "aldermoor", [], {"agentless_clients", "protocol_unsupported"}, "disqualify_early", False),
    ("firewall drops cluster API", "brightloom", [("probe", {"resource": "k8s-api", "mode": "timeout"})], {"port_blocked"}, "proceed_after_fix", False),
    ("CI service down", "brightloom", [("probe", {"resource": "ci", "mode": "refused"})], {"service_not_listening"}, "proceed_after_fix", False),
    ("IdP group renamed", "brightloom", [("rename_group", {"group": "platform", "to": "Platform"})], {"idp_group_mismatch"}, "proceed_after_fix", False),
    ("unlisted users in use", "brightloom", [("drift", {})], {"access_drift"}, "proceed_after_fix", False),
    ("no posture signal for platform", "brightloom", [("posture_missing", {})], {"posture_signal_missing"}, "proceed_after_fix", False),
    ("DNS gap after the fix", "kestrel", [("fix", {"fix": "dns:dc-east"})], set(), "proceed", True),
    ("one agentless device", "brightloom", [("add_agentless", {"n": 1})], {"agentless_clients"}, "disqualify_early", False),
    ("multicast resource added", "brightloom", [("add_resource", {"id": "discovery", "address": "239.1.1.1", "proto": "multicast", "ports": [5353], "site": "aws-vpc"})],
     {"protocol_unsupported"}, "disqualify_early", False),
    ("DNS fixed, then firewall", "kestrel", [("fix", {"fix": "dns:dc-east"}), ("probe", {"resource": "pacs", "mode": "timeout"})], {"port_blocked"}, "proceed_after_fix", False),
]


def build(base: str, muts: list) -> dict:
    c = data.get(base)
    for kind, kw in muts:
        if kind == "fix":
            data.apply_fix(c, kw["fix"])
        else:
            c = data.mutate(c, kind, **kw)
    return c


def run() -> dict:
    rows = []
    per_cause: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for name, base, muts, causes, verdict, ready in SCENARIOS:
        out = engine.full(build(base, muts))
        got = {f["cause"] for f in out["findings"]}
        for cause in causes | got:
            key = "tp" if cause in causes and cause in got else "fp" if cause in got else "fn"
            per_cause[cause][key] += 1
        rows.append({"scenario": name, "expected_causes": sorted(causes), "got_causes": sorted(got),
                     "cause_ok": got == causes, "expected_verdict": verdict, "got_verdict": out["decision"]["verdict"],
                     "verdict_ok": out["decision"]["verdict"] == verdict, "expected_ready": ready,
                     "got_ready": out["status"] == "ready", "ready_ok": (out["status"] == "ready") == ready})
    n = len(rows)
    summary = {"scenarios": n, "cause_exact": sum(r["cause_ok"] for r in rows) / n, "verdict_acc": sum(r["verdict_ok"] for r in rows) / n,
               "ready_acc": sum(r["ready_ok"] for r in rows) / n}
    classes = [{"cause": k, **v, "precision": v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else 0.0,
                "recall": v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else 0.0} for k, v in sorted(per_cause.items())]
    gate = summary["verdict_acc"] == 1.0 and summary["ready_acc"] == 1.0 and summary["cause_exact"] >= 0.9
    return {"summary": summary, "classes": classes, "rows": rows, "gate_pass": gate}


def markdown(r: dict) -> str:
    s = r["summary"]
    lines = ["# Eval report", "", f"{s['scenarios']} labelled scenarios. Cause exact match {s['cause_exact']:.0%}, verdict {s['verdict_acc']:.0%}, "
             f"ready/blocked {s['ready_acc']:.0%}. Gate (verdict and ready 100%, cause >= 90%): {'PASS' if r['gate_pass'] else 'FAIL'}.", "",
             "| scenario | expected causes | got | verdict | ready |", "|---|---|---|---|---|"]
    for x in r["rows"]:
        lines.append(f"| {x['scenario']} | {', '.join(x['expected_causes']) or '-'} | {', '.join(x['got_causes']) or '-'} | "
                     f"{x['got_verdict']} {'ok' if x['verdict_ok'] else 'WRONG'} | {'ready' if x['got_ready'] else 'blocked'} {'ok' if x['ready_ok'] else 'WRONG'} |")
    lines += ["", "| cause | tp | fp | fn | precision | recall |", "|---|---|---|---|---|---|"]
    for c in r["classes"]:
        lines.append(f"| {c['cause']} | {c['tp']} | {c['fp']} | {c['fn']} | {c['precision']:.2f} | {c['recall']:.2f} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = run()
    text = markdown(res)
    print(text)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if res["gate_pass"] else 1)
