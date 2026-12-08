"""Offline eval: labelled scenarios, each a customer plus faults injected by hand with the expected outcome written first.

    python -m helmdebug.evaluate        # prints the report and writes eval-report.md
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

from . import chart, data, engine

# (scenario, base customer, mutations, expected causes, expected status)
SCENARIOS = [
    ("healthy install", "harborline", [], set(), "ready"),
    ("failed upgrade as recorded", "fenwick", [], {"image_pull_unauthorized", "storage_class_missing", "probe_port_mismatch"}, "ready"),
    ("old cluster as recorded", "orrin", [], {"cluster_incompatible", "memory_limit_too_low", "ingress_tls_missing"}, "blocked"),
    ("rotated registry secret", "harborline", [("fault", "image_pull_unauthorized")], {"image_pull_unauthorized"}, "ready"),
    ("renamed storage class", "harborline", [("fault", "storage_class_missing")], {"storage_class_missing"}, "ready"),
    ("probe on the wrong port", "harborline", [("fault", "probe_port_mismatch")], {"probe_port_mismatch"}, "ready"),
    ("memory limit too low", "harborline", [("fault", "memory_limit_too_low")], {"memory_limit_too_low"}, "ready"),
    ("certificate missing, none to use", "harborline", [("fault", "ingress_tls_missing")], {"ingress_tls_missing"}, "blocked"),
    ("certificate renamed", "harborline", [("tls_renamed",)], {"ingress_tls_missing"}, "ready"),
    ("ingress class not installed", "harborline", [("fault", "ingress_class_missing")], {"ingress_class_missing"}, "ready"),
    ("requests fit no node", "harborline", [("fault", "unschedulable_requests")], {"unschedulable_requests"}, "ready"),
    ("egress to auth blocked", "harborline", [("fault", "egress_blocked")], {"egress_blocked"}, "ready"),
    ("rbac switched off", "harborline", [("fault", "rbac_missing")], {"rbac_missing"}, "ready"),
    ("autoscaler on an old cluster", "harborline", [("fault", "cluster_incompatible")], {"cluster_incompatible"}, "ready"),
    ("misspelled values key", "harborline", [("fault", "values_key_typo")], {"values_key_typo"}, "ready"),
    ("fault with no log yet", "harborline", [("latent", "egress_blocked")], {"egress_blocked"}, "ready"),
    ("log claims OOM, limit is fine", "harborline", [("symptom", "memory_limit_too_low")], {"memory_limit_too_low"}, "blocked"),
    ("two faults", "harborline", [("fault", "image_pull_unauthorized"), ("fault", "memory_limit_too_low")],
     {"image_pull_unauthorized", "memory_limit_too_low"}, "ready"),
    ("three faults", "harborline", [("fault", "egress_blocked"), ("fault", "storage_class_missing"), ("fault", "rbac_missing")],
     {"egress_blocked", "storage_class_missing", "rbac_missing"}, "ready"),
]

# (case, customer, text builder, expected status, expected cause or None)
PATCHES = [
    ("values unchanged", "harborline", lambda c: chart.dump(c["values"]), "ready", None),
    ("readiness port 9999", "harborline", lambda c: chart.dump(chart.apply_ops(c["values"], [{"op": "set", "path": "probes.readinessPort", "value": 9999}])),
     "blocked", "probe_port_mismatch"),
    ("customer's own attempt", "fenwick", lambda c: data.suggestion_text(c), "blocked", "image_pull_unauthorized"),
    ("customer's own attempt", "orrin", lambda c: data.suggestion_text(c), "blocked", "cluster_incompatible"),
    ("bigger memory limit", "harborline", lambda c: chart.dump(chart.apply_ops(c["values"], [{"op": "set", "path": "resources.limits.memory", "value": "1Gi"}])),
     "ready", None),
    ("broken yaml", "harborline", lambda c: "replicas: [", "blocked", None),
    ("bad quantity", "harborline", lambda c: chart.dump(chart.apply_ops(c["values"], [{"op": "set", "path": "resources.limits.memory", "value": "lots"}])),
     "blocked", None),
]


def build(base: str, muts: list) -> dict:
    c = data.get(base)
    for m in muts:
        if m[0] == "fault":
            c = data.inject(c, m[1])
        elif m[0] == "latent":
            c = data.inject(c, m[1], log=False)
        elif m[0] == "symptom":
            c = data.with_log(c, m[1])
        elif m[0] == "tls_renamed":
            c["values"]["ingress"]["tlsSecret"] = "old-tls"
            c = data.with_log(c, "ingress_tls_missing")
    return c


def run() -> dict:
    rows = []
    per_cause: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for name, base, muts, causes, status in SCENARIOS:
        out = engine.full(build(base, muts))
        got = {f["id"] for f in out["findings"]}
        for cause in causes | got:
            key = "tp" if cause in causes and cause in got else "fp" if cause in got else "fn"
            per_cause[cause][key] += 1
        rows.append({"scenario": name, "expected_causes": sorted(causes), "got_causes": sorted(got), "cause_ok": got == causes,
                     "expected_status": status, "got_status": out["status"], "status_ok": out["status"] == status})
    prow = []
    for name, cid, builder, status, cause in PATCHES:
        c = data.get(cid)
        res = engine.validate(c, builder(c))
        causes = {i["cause"] for i in res["issues"]}
        prow.append({"case": f"{cid}: {name}", "expected_status": status, "got_status": res["status"], "expected_cause": cause or "-",
                     "got_causes": sorted(causes), "ok": res["status"] == status and (cause is None or cause in causes)})
    n = len(rows)
    summary = {"scenarios": n, "cause_exact": sum(r["cause_ok"] for r in rows) / n, "status_acc": sum(r["status_ok"] for r in rows) / n,
               "patch_cases": len(prow), "patch_acc": sum(r["ok"] for r in prow) / len(prow)}
    classes = [{"cause": k, **v, "precision": v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else 0.0,
                "recall": v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else 0.0} for k, v in sorted(per_cause.items())]
    gate = summary["status_acc"] == 1.0 and summary["patch_acc"] == 1.0 and summary["cause_exact"] >= 0.9
    return {"summary": summary, "classes": classes, "rows": rows, "patches": prow, "gate_pass": gate}


def markdown(r: dict) -> str:
    s = r["summary"]
    lines = ["# Eval report", "", f"{s['scenarios']} labelled scenarios: cause exact match {s['cause_exact']:.0%}, ready/blocked {s['status_acc']:.0%}. "
             f"{s['patch_cases']} patch cases: {s['patch_acc']:.0%}. Gate (status and patch 100%, cause >= 90%): {'PASS' if r['gate_pass'] else 'FAIL'}.", "",
             "| scenario | expected causes | got | status |", "|---|---|---|---|"]
    for x in r["rows"]:
        lines.append(f"| {x['scenario']} | {', '.join(x['expected_causes']) or '-'} | {', '.join(x['got_causes']) or '-'} | {x['got_status']} {'ok' if x['status_ok'] else 'WRONG'} |")
    lines += ["", "| patch case | expected | got | causes found |", "|---|---|---|---|"]
    for x in r["patches"]:
        lines.append(f"| {x['case']} | {x['expected_status']} ({x['expected_cause']}) | {x['got_status']} {'ok' if x['ok'] else 'WRONG'} | {', '.join(x['got_causes']) or '-'} |")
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
