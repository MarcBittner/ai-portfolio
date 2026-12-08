"""Offline eval: labelled scenarios (a customer plus injected faults, expected causes, verdict and readiness written first)
and labelled free-text asks (expected route).

    python -m ciengage.evaluate        # prints the report and writes eval-report.md
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

from . import data, engine

# (scenario, base customer, fixes, [(mutation, kwargs)], expected causes, expected verdict, expected ready)
SCENARIOS = [
    ("clean customer", "orchard", [], [], set(), "proceed", True),
    ("image builds on a queue without a container runtime", "tessera", [], [], {"tool_missing_on_queue"}, "proceed_after_fix", False),
    ("no gap in the history", "quarry", [], [], set(), "decline", False),
    ("secret not exposed on the queue", "orchard", [], [("remove_env", {"queue": "default", "name": "REGISTRY_TOKEN"})], {"env_secret_missing"}, "proceed_after_fix", False),
    ("test reports no longer collected", "orchard", [], [("drop_artifacts", {"step": "unit-tests"})], {"artifact_path_mismatch"}, "proceed_after_fix", False),
    ("carried-over timeout of 4 minutes", "orchard", [], [("timeout", {"step": "unit-tests", "minutes": 4})], {"timeout_below_p95"}, "proceed_after_fix", False),
    ("step points at a queue that does not exist", "orchard", [], [("typo_queue", {"step": "lint", "to": "defualt"})], {"queue_unknown"}, "proceed_after_fix", False),
    ("history exported before the pool was resized", "orchard", [], [("stale_history", {"queue": "default", "agents": 22})], {"history_stale"}, "proceed_after_fix", False),
    ("account quota of 8 agents", "orchard", [], [("quota", {"queue": "default", "n": 8})], {"quota_ceiling"}, "proceed_after_fix", False),
    ("budget cap at 15% of today", "orchard", [], [("budget", {"pct": 15})], set(), "decline", False),
    ("runtime added, then clean", "tessera", ["tool:build:docker"], [], set(), "proceed", True),
    ("runtime added, secret missing", "tessera", ["tool:build:docker"], [("remove_env", {"queue": "build", "name": "NPM_TOKEN"})], {"env_secret_missing"}, "proceed_after_fix", False),
    ("two faults: runtime and a typo", "tessera", [], [("typo_queue", {"step": "scan-image", "to": "bulid"})], {"tool_missing_on_queue", "queue_unknown"}, "proceed_after_fix", False),
    ("runtime added, test queue loses postgres", "tessera", ["tool:build:docker"], [("remove_tool", {"queue": "test", "tool": "postgres"})], {"tool_missing_on_queue"}, "proceed_after_fix", False),
]

FINDINGS = {"orchard": {"queue_starvation", "serial_step", "retry_waste", "idle_pool"}, "tessera": {"queue_starvation", "serial_step", "idle_pool"}, "quarry": set()}

# (ask text, customer, expected route)
ASKS = [
    ("Run a two-day workshop for the platform team", "orchard", "route_out"),
    ("Convert 300 jobs from the old server", "orchard", "route_out"),
    ("Provide an embedded contractor on call", "quarry", "route_out"),
    ("Make the unit tests faster with sharding", "orchard", "in_scope"),
    ("Shorten the wait for agents in the morning", "orchard", "in_scope"),
    ("Quarantine flaky tests", "orchard", "product_gap"),
    ("Chargeback report of spend per team", "orchard", "product_gap"),
    ("Add arm64 runners for the mobile build", "orchard", "change_request"),
    ("A slide deck of build minutes for the board", "quarry", "change_request"),
    ("Run builds on GPU machines", "tessera", "change_request"),
]


def build(base: str, fixes: list, muts: list) -> dict:
    c = data.get(base, fixes)
    for kind, kw in muts:
        c = data.mutate(c, kind, **kw)
    return c


def run() -> dict:
    rows = []
    per_cause: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    outs = {}
    for name, base, fixes, muts, causes, verdict, ready in SCENARIOS:
        out = engine.full(build(base, fixes, muts))
        outs[base, tuple(fixes), not muts] = out
        got = {d["cause"] for d in out["diagnosis"]}
        for cause in causes | got:
            key = "tp" if cause in causes and cause in got else "fp" if cause in got else "fn"
            per_cause[cause][key] += 1
        rows.append({"scenario": name, "expected_causes": sorted(causes), "got_causes": sorted(got), "cause_ok": got == causes,
                     "expected_verdict": verdict, "got_verdict": out["decision"]["verdict"], "verdict_ok": out["decision"]["verdict"] == verdict,
                     "expected_ready": ready, "got_ready": out["status"] == "ready", "ready_ok": (out["status"] == "ready") == ready})
    gaps = []
    for cid, want in FINDINGS.items():
        got = {f["type"] for f in engine.full(data.get(cid))["findings"]}
        gaps.append({"customer": cid, "expected": sorted(want), "got": sorted(got), "ok": got == want})
    asks = []
    for text, cid, want in ASKS:
        c = data.get(cid)
        got = engine.classify_text(text, c, engine.analyze(c))["route"]
        asks.append({"ask": text, "customer": cid, "expected": want, "got": got, "ok": got == want})
    n = len(rows)
    summary = {"scenarios": n, "cause_exact": sum(r["cause_ok"] for r in rows) / n, "verdict_acc": sum(r["verdict_ok"] for r in rows) / n,
               "ready_acc": sum(r["ready_ok"] for r in rows) / n, "findings_ok": all(g["ok"] for g in gaps), "ask_acc": sum(a["ok"] for a in asks) / len(asks)}
    classes = [{"cause": k, **v, "precision": v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else 0.0,
                "recall": v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else 0.0} for k, v in sorted(per_cause.items())]
    gate = (summary["verdict_acc"] == 1.0 and summary["ready_acc"] == 1.0 and summary["cause_exact"] >= 0.9
            and summary["findings_ok"] and summary["ask_acc"] >= 0.9)
    return {"summary": summary, "classes": classes, "rows": rows, "findings": gaps, "asks": asks, "gate_pass": gate}


def markdown(r: dict) -> str:
    s = r["summary"]
    lines = ["# Eval report", "", f"{s['scenarios']} labelled scenarios. Cause exact match {s['cause_exact']:.0%}, verdict {s['verdict_acc']:.0%}, "
             f"ready/blocked {s['ready_acc']:.0%}. Gap detection per customer: {'all match' if s['findings_ok'] else 'MISMATCH'}. "
             f"Ask routing {s['ask_acc']:.0%} of {len(r['asks'])}. Gate (verdict and ready 100%, cause >= 90%, gaps match, asks >= 90%): "
             f"{'PASS' if r['gate_pass'] else 'FAIL'}.", "",
             "| scenario | expected causes | got | verdict | ready |", "|---|---|---|---|---|"]
    for x in r["rows"]:
        lines.append(f"| {x['scenario']} | {', '.join(x['expected_causes']) or '-'} | {', '.join(x['got_causes']) or '-'} | "
                     f"{x['got_verdict']} {'ok' if x['verdict_ok'] else 'WRONG'} | {'ready' if x['got_ready'] else 'blocked'} {'ok' if x['ready_ok'] else 'WRONG'} |")
    lines += ["", "| cause | tp | fp | fn | precision | recall |", "|---|---|---|---|---|---|"]
    for c in r["classes"]:
        lines.append(f"| {c['cause']} | {c['tp']} | {c['fp']} | {c['fn']} | {c['precision']:.2f} | {c['recall']:.2f} |")
    lines += ["", "| gap detection | expected | got |", "|---|---|---|"]
    for g in r["findings"]:
        lines.append(f"| {g['customer']} | {', '.join(g['expected']) or '-'} | {', '.join(g['got']) or '-'} {'ok' if g['ok'] else 'WRONG'} |")
    lines += ["", "| ask | customer | expected route | got |", "|---|---|---|---|"]
    for a in r["asks"]:
        lines.append(f"| {a['ask']} | {a['customer']} | {a['expected']} | {a['got']} {'ok' if a['ok'] else 'WRONG'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = run()
    text = markdown(res)
    print(text)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if res["gate_pass"] else 1)
