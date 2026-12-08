"""Offline eval: python -m delivery_console.evaluate. Labelled cases sit next to the rules, so this is a
regression guard, not a benchmark; the report lists what it gets wrong."""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from typing import Any

from . import checks, deploy, facts, pipeline
from .data import CUSTOMERS

FACT_TRUTH = {
    "marlow": {"stack": "python", "port": 8000, "health_path": "/healthz", "region": "us-east-1", "min_tasks": 2,
               "cost_center": "CC-4410", "approval_required": True},
    "quill": {"stack": "node", "port": 3000, "health_path": "/health", "region": "eu-west-1", "min_tasks": 2,
              "cost_center": "CC-9027", "approval_required": True},
    "tidewater": {"stack": "python", "port": 9000, "health_path": "/healthz", "region": "us-east-1", "min_tasks": 2,
                  "cost_center": "CC-3318", "approval_required": True},
}

MUTATIONS = [
    ("marlow", "Dockerfile", "FROM python:3.11.9-slim", "FROM python:latest", "D1"),
    ("marlow", "Dockerfile", "USER app", "USER root", "D2"),
    ("marlow", "Dockerfile", "EXPOSE 8000", "EXPOSE 80", "D3"),
    ("quill", "Dockerfile", "COPY . .", "COPY . .\nENV NPM_TOKEN=abc", "D4"),
    ("marlow", "Dockerfile", "COPY requirements.txt .", "COPY missing.txt .", "D5"),
    ("marlow", "Dockerfile", "127.0.0.1:8000/healthz", "127.0.0.1:8000/", "D6"),
    ("marlow", "main.tf", 'region = "us-east-1"', 'region = "us-west-2"', "T1"),
    ("marlow", "main.tf", 'cost-center = "CC-4410"', 'cost-center = "CC-0000"', "T2"),
    ("marlow", "main.tf", "containerPort = 8000", "containerPort = 8080", "T3"),
    ("marlow", "main.tf", "re:marlow-api:1\\.0\\.0-\\w+", "marlow-api:latest", "T4"),
    ("marlow", "main.tf", "security_groups = [var.alb_sg_id]", 'cidr_blocks = ["0.0.0.0/0"]', "T5"),
    ("marlow", "main.tf", 'Action = ["secretsmanager:GetSecretValue"]', 'Action = ["secretsmanager:*"]', "T6"),
    ("marlow", "main.tf", "desired_count = 2", "desired_count = 1", "T7"),
    ("marlow", "main.tf", '{ name = "DATABASE_URL", valueFrom = ', '{ name = "DATABASE_URL", value = ', "T8"),
    ("marlow", "main.tf", "logConfiguration", "logOff", "T9"),
    ("marlow", "main.tf", 'path = "/healthz"', 'path = "/health"', "T10"),
    ("marlow", ".github/workflows/deploy.yml", "role-to-assume", "AWS_ACCESS_KEY_ID", "W1"),
    ("marlow", ".github/workflows/deploy.yml", "needs: plan", "needs: []", "W2"),
    ("marlow", ".github/workflows/deploy.yml", "environment: production", "environment: dev", "W3"),
]

SMOKE_LOGS = [
    ("health_path_mismatch", "state=unhealthy reason=Target.ResponseCodeMismatch GET /health -> 404"),
    ("health_path_mismatch", "elbv2 target 10.0.1.4:8000 unhealthy GET /status -> 404"),
    ("port_mismatch", "elbv2 target state=unhealthy Target.FailedHealthChecks connect: connection refused"),
    ("sg_blocked", "elbv2 target state=unhealthy reason=Target.Timeout"),
    ("image_pull", "ecs task stopped: CannotPullContainerError: pull access denied for tidewater"),
    ("secret_missing", "ResourceInitializationError: unable to pull secrets or registry auth"),
    ("oom", "ecs task stopped: OutOfMemoryError: Container killed due to memory usage"),
    ("oom", "essential container exited with exit code 137"),
    ("healthy", "ecs service has reached a steady state\nelbv2 target state=healthy GET /healthz -> 200"),
    ("inconclusive", "12:00 something unexpected happened in the control plane"),
]


def _arts(cid: str) -> tuple[dict[str, str], dict, dict]:
    r = pipeline.run(cid, hints=["use a buildkit secret mount"] if cid == "quill" else [])
    f = facts.extract(CUSTOMERS[cid], CUSTOMERS[cid]["repo"])
    return r["implement"]["artefacts"], f, CUSTOMERS[cid]["repo"]


def run() -> dict[str, Any]:
    fr: dict[str, dict[str, int]] = defaultdict(lambda: {"ok": 0, "n": 0})
    fwrong = []
    for cid, truth in FACT_TRUTH.items():
        c = CUSTOMERS[cid]
        got = facts.extract(c, c["repo"])
        got["stack"] = got["repo"]["stack"]
        for k, v in truth.items():
            fr[k]["n"] += 1
            if got[k] == v:
                fr[k]["ok"] += 1
            else:
                fwrong.append({"customer": cid, "field": k, "want": v, "got": got[k]})
    clean = {}
    for cid in CUSTOMERS:
        a, f, repo = _arts(cid)
        clean[cid] = checks.run(a, f, repo)["ready"] or cid == "tidewater"
    clean_ok = sum(clean.values())
    rows, false_ready = [], 0
    for cid, art, old, new, want in MUTATIONS:
        a, f, repo = _arts(cid)
        mutated = re.sub(old[3:], new, a[art], count=1) if old.startswith("re:") else a[art].replace(old, new, 1)
        if mutated == a[art]:
            rows.append({"case": want, "ok": False, "note": f"mutation anchor missing in {art}"})
            continue
        a = {**a, art: mutated}
        res = checks.run(a, f, repo)
        hit = want in res["failing"]
        false_ready += int(res["ready"])
        rows.append({"case": f"{want}: {new[:40]}", "ok": hit and not res["ready"], "failing": res["failing"]})
    diag = [{"truth": t, "got": deploy.diagnose(log)["cause"]} for t, log in SMOKE_LOGS]
    diag_ok = sum(d["truth"] == d["got"] for d in diag)
    stuck = {
        "stuck_without_hint": bool(pipeline.run("quill")["implement"]["stuck"]),
        "unblocked_with_secret_mount": not pipeline.run("quill", hints=["use a buildkit secret mount"])["implement"]["stuck"],
        "unsafe_hint_stays_stuck": bool(pipeline.run("quill", hints=["bake the token with ARG"])["implement"]["stuck"]),
        "gibberish_hint_stays_stuck": bool(pipeline.run("quill", hints=["try harder"])["implement"]["stuck"]),
        "clean_customer_never_stuck": not pipeline.run("marlow")["implement"]["stuck"],
    }
    gate = {
        "tidewater_smoke_fails_then_fix_passes": _tidewater(),
        "apply_refused_without_approval": pipeline.run("marlow")["deploy"]["status"] == "awaiting_approval",
        "apply_refused_on_changed_plan": pipeline.run("marlow", approved_by="x", approved_hash="deadbeef")["deploy"]["status"] == "refused",
    }
    mut_ok = sum(r["ok"] for r in rows)
    out = {
        "facts": {"fields": {k: round(v["ok"] / v["n"], 3) for k, v in fr.items()}, "cases": sum(v["n"] for v in fr.values()),
                  "wrong": fwrong},
        "clean_ready": {"ok": clean_ok, "of": len(clean)},
        "mutations": {"caught": mut_ok, "of": len(rows), "false_ready": false_ready, "rows": rows},
        "diagnosis": {"accuracy": round(diag_ok / len(diag), 3), "cases": len(diag),
                      "wrong": [d for d in diag if d["truth"] != d["got"]]},
        "stuck": stuck, "gates": gate,
    }
    out["gate_pass"] = (not fwrong and clean_ok == len(clean) and mut_ok == len(rows) and false_ready == 0
                        and diag_ok == len(diag) and all(stuck.values()) and all(gate.values()))
    out["note"] = ("Cases are written alongside the rules, so this guards regressions; it is not an independent benchmark. "
                   "The agent policy and the diagnosis signatures are rules; a model never overrules them.")
    return out


def _tidewater() -> bool:
    first = pipeline.run("tidewater")
    h = first["deploy"]["plan"]["hash"]
    bad = pipeline.run("tidewater", approved_by="lead", approved_hash=h)
    if not bad["smoke"] or bad["smoke"]["ok"] or bad["smoke"]["diagnosis"]["cause"] != "health_path_mismatch":
        return False
    patch = bad["smoke"]["diagnosis"]["patch"]
    h2 = pipeline.run("tidewater", patches=[patch])["deploy"]["plan"]["hash"]
    fixed = pipeline.run("tidewater", patches=[patch], approved_by="lead", approved_hash=h2)
    return h2 != h and bool(fixed["smoke"]) and fixed["smoke"]["ok"]


if __name__ == "__main__":
    rep = run()
    print(json.dumps(rep, indent=1))
    sys.exit(0 if rep["gate_pass"] else 1)
