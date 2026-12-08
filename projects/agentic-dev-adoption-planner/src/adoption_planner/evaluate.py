"""Offline eval: labelled sentences, logs, validator mutations, adoption series, pattern mining, grounding.

Cases were written alongside the rules: a regression guard, not a benchmark. Known misses are kept in."""
from __future__ import annotations

import json
import re
from typing import Any

from .adoption import assess
from .arch import plan
from .artifact import build, build_spec, render, validate
from .data import CUSTOMERS
from .diagnose import diagnose
from .extract import TAGS, extract
from .patterns import mine

SENTENCES: list[tuple[str, set[str]]] = [
    ("Our clusters run on AWS using EKS.", {"aws"}),
    ("We are standardising on Azure and AKS.", {"azure"}),
    ("Developer workspaces are air-gapped from the internet.", {"airgap"}),
    ("There is no direct internet from build agents.", {"airgap"}),
    ("The proxy is TLS-inspecting and needs our corporate CA.", {"tls_inspect"}),
    ("Several people pasted their personal API keys into the shell profile.", {"env_keys"}),
    ("Keys sit in environment variables on laptops.", {"env_keys"}),
    ("There is no audit log of what the agents changed.", {"no_audit"}),
    ("We cannot tell afterwards what the bots did.", {"no_audit"}),
    ("We need SOC 2 evidence by March.", {"compliance"}),
    ("A DORA review starts next quarter.", {"compliance"}),
    ("Sign-in is Okta over SAML.", {"idp"}),
    ("All infrastructure is Terraform, one repo per environment.", {"terraform"}),
    ("A human must approve every merge.", {"human_gate"}),
    ("Production changes need sign-off from two people.", {"human_gate"}),
    ("Internal names only resolve inside the VNet.", {"azure", "split_dns"}),
    ("We run two regions for disaster recovery.", {"dr"}),
    ("Developers connect over Tailscale.", {"overlay_net"}),
    ("We review the cloud bill every Friday.", {"finops"}),
    ("They went back to calling the provider directly.", {"direct_provider"}),
    ("People say waiting for approval takes too long.", {"approval_wait"}),
    ("The cafeteria opens at noon.", set()),
    ("Lunch is on us after the workshop.", set()),
    ("The team is based in Denver.", set()),
]

LOGS: list[tuple[str, str]] = [
    ("POST https://gw.example/v1/run: x509: certificate signed by unknown authority", "untrusted_inspection_ca"),
    ("tls: failed to verify: unable to get local issuer certificate", "untrusted_inspection_ca"),
    ("dial tcp: lookup agents.example.net: no such host", "gateway_dns"),
    ("curl: (6) could not resolve host: agents.example.net", "gateway_dns"),
    ("AccessDenied: not authorized to perform sts:AssumeRoleWithWebIdentity", "identity_denied"),
    ("AADSTS70021 no matching federated identity record", "identity_denied"),
    ("pod ws-3 OOMKilled exit 137", "oom"),
    ("approval requested merge pr=9 approver=mgr-1 queued", "approval_queue"),
    ("x509: certificate signed by unknown authority\nlookup gw: no such host", "untrusted_inspection_ca"),
    ("session started ok", "inconclusive"),
    ("agent restarted after deploy", "inconclusive"),
    ("tls handshake error from a scanner", "inconclusive"),
]

MUTATIONS: list[tuple[str, Any]] = [
    ("egress opened", lambda t: t.replace('"gateway-only"', '"open"')),
    ("wildcard destination", lambda t: t.replace(':443"]', ':443", "*"]')),
    ("key from environment", lambda t: re.sub(r'(credential_source = )"[^"]+"', r'\1"env"', t)),
    ("audit sink removed", lambda t: re.sub(r"\n\s*audit_sink = .*", "", t)),
    ("merge approval removed", lambda t: re.sub(r'(human_approval = )\[.*\]', r'\1["deploy"]', t)),
    ("empty allowlist", lambda t: re.sub(r"(egress_allow = ).*", r"\1[]", t)),
]

SERIES: list[tuple[str, list[dict[str, Any]], str]] = [
    ("flat and healthy", [{"week": w, "sessions": 10 * w, "via_gateway": 100, "approval_wait_h": 5}
                         for w in range(1, 7)],
     "none"),
    ("gateway share collapses", [{"week": w, "sessions": 50, "via_gateway": 100 - 15 * w, "approval_wait_h": 5}
                                 for w in range(1, 7)], "bypassing_gateway"),
    ("approval wait explodes", [{"week": w, "sessions": 50, "via_gateway": 100, "approval_wait_h": 3 + 8 * w}
                                for w in range(1, 7)], "approval_bottleneck"),
    ("usage falls, nothing else", [{"week": w, "sessions": [20, 60, 90, 70, 55, 50][w - 1], "via_gateway": 100,
                                    "approval_wait_h": 5} for w in range(1, 7)], "onboarding_gap"),
]

EXPECTED_CAUSE = {"larch": None, "tern": "untrusted_inspection_ca", "quill": None}
EXPECTED_HEALTH = {"larch": "healthy", "tern": "get-well", "quill": "get-well"}
EXPECTED_STATUS = {"larch": "ready", "tern": "blocked", "quill": "ready"}


def _f1(tp: int, fp: int, fn: int) -> dict[str, float]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def run() -> dict[str, Any]:
    per = {t: {"tp": 0, "fp": 0, "fn": 0} for t in TAGS}
    wrong = []
    for text, truth in SENTENCES:
        got = {f["tag"] for f in extract([{"id": "E", "who": "x", "text": text}])}
        for t in TAGS:
            per[t]["tp"] += t in truth and t in got
            per[t]["fp"] += t in got and t not in truth
            per[t]["fn"] += t in truth and t not in got
        if got != truth:
            wrong.append({"text": text, "got": sorted(got), "truth": sorted(truth)})
    tp, fp, fn = (sum(v[k] for v in per.values()) for k in ("tp", "fp", "fn"))
    ext = {**_f1(tp, fp, fn), "cases": len(SENTENCES), "wrong": wrong,
           "per_tag": {t: {**v, "recall": round(v["tp"] / (v["tp"] + v["fn"]), 2) if v["tp"] + v["fn"] else None}
                       for t, v in per.items() if v["tp"] + v["fp"] + v["fn"]}}

    dwrong = [{"truth": truth, "got": diagnose(log, [])["cause"]} for log, truth in LOGS
              if diagnose(log, [])["cause"] != truth]
    diag = {"accuracy": round(1 - len(dwrong) / len(LOGS), 3), "cases": len(LOGS), "wrong": dwrong}

    rows, false_ready = [], 0
    for cid, c in CUSTOMERS.items():
        b = build(c)
        rows.append({"case": f"{cid} as generated", "ok": b["status"] == EXPECTED_STATUS[cid],
                     "ready": b["validation"]["ready"]})
    clean = CUSTOMERS["larch"]
    base = render(build_spec(clean))
    for name, fn_ in MUTATIONS:
        res = validate(clean, fn_(base))
        rows.append({"case": f"larch, {name}", "ok": not res["ready"], "ready": res["ready"]})
        false_ready += res["ready"]
    val = {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "false_ready": false_ready, "rows": rows}

    adopt_rows = [{"case": n, "got": assess(s)["cause"], "truth": t} for n, s, t in SERIES]
    for cid, c in CUSTOMERS.items():
        a = assess(c["metrics"])
        adopt_rows.append({"case": f"{cid} recorded", "got": a["status"], "truth": EXPECTED_HEALTH[cid]})
    adoption = {"cases": len(adopt_rows), "passed": sum(r["got"] == r["truth"] for r in adopt_rows),
                "rows": adopt_rows}

    tern = diagnose("\n".join(CUSTOMERS["tern"]["logs"]), CUSTOMERS["tern"]["notes"])
    tern_ok = tern["cause"] == EXPECTED_CAUSE["tern"] and tern["note"] is not None
    pats = {p["tag"] for p in mine()["patterns"]}
    pat_ok = {"idp", "terraform", "human_gate", "tls_inspect", "split_dns", "no_audit"} <= pats

    items = ungrounded = unsourced = 0
    for c in CUSTOMERS.values():
        p = plan(c)
        notes = {n["id"]: n["text"] for n in c["notes"]}
        for f in p["facts"]:
            items += 1
            ungrounded += f["quote"] not in notes.get(f["note"], "")
        for r in p["risks"]:
            items += 1
            unsourced += r["source"] not in notes or r["quote"] not in notes[r["source"]]
    gate = (ext["f1"] >= 0.9 and diag["accuracy"] >= 0.9 and val["passed"] == val["cases"] and false_ready == 0
            and adoption["passed"] == adoption["cases"] and tern_ok and pat_ok and ungrounded + unsourced == 0)
    return {"extraction": ext, "diagnosis": diag, "validator": val, "adoption": adoption,
            "tern_diagnosis_correct": tern_ok, "patterns_ok": pat_ok,
            "grounding": {"items": items, "ungrounded": ungrounded + unsourced}, "gate_pass": gate,
            "note": "Cases are written alongside the rules: a regression guard, not a benchmark. "
                    "Known misses stay in the set."}


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k not in ("extraction",)}, indent=1))
    print("extraction", {k: r["extraction"][k] for k in ("precision", "recall", "f1", "cases")})
    print("GATE", "PASS" if r["gate_pass"] else "FAIL")
    raise SystemExit(0 if r["gate_pass"] else 1)
