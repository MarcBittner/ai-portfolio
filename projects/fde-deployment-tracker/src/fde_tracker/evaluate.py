"""Offline eval. Cases are authored next to the rules: a regression guard, not a benchmark."""
from __future__ import annotations

import json
from typing import Any

from .data import CUSTOMERS
from .diagnose import diagnose
from .extract import extract_rules, grounded
from .integrate import build_artifact, mutate, validate
from .plan import build_plan
from .playbook import mine

C, F = "customer", "fde"
EXTRACT: list[tuple[str, str, list[tuple[str, str]]]] = [
    (F, "We'll migrate the SFTP export to the API by 2026-12-10.", [("legacy_format", "commitment")]),
    (C, "Everything must stay in the UK.", [("data_residency", "requirement")]),
    (C, "We cannot open the firewall until the change board meets.", [("ip_allowlist", "blocker")]),
    (C, "Please send the SOC 2 report by 2026-12-02.", [("security_review", "commitment")]),
    (C, "We are blocked on SSO approval from the Okta admins.", [("sso", "blocker")]),
    (F, "We will train the support leads next week.", [("training", "commitment")]),
    (C, "Our p95 latency has to stay under two seconds.", [("sla", "requirement")]),
    (C, "The weather was awful on the way here.", []),
    (F, "Nice to meet the whole team.", []),
    (C, "Only SAML is allowed here, no passwords.", [("sso", "requirement")]),
    (C, "Our GDPR officer reviews anything with personal data.", [("pii", "context")]),
    (F, "I'll write the runbook by 2026-12-20.", [("training", "commitment")]),
    (C, "We hit the rate limit every Monday morning.", [("rate_limit", "context")]),
    (C, "Throttling is a must for our batch jobs.", [("rate_limit", "requirement")]),
    (C, "They rotated the keys after the audit.", [("secret_rotation", "context")]),
    (C, "A pen test is pending with an outside firm.", [("security_review", "blocker")]),
    (F, "We'll confirm the VPN route by 2026-12-04.", [("ip_allowlist", "commitment")]),
    (C, "Patient names appear in the free text.", [("pii", "context")]),
    (C, "We require EU-only processing.", [("data_residency", "requirement")]),
    (C, "Our legal team has not yet approved the vendor paperwork.", [("security_review", "blocker")]),
    (C, "The auditors want the SOC2 evidence in a spreadsheet.", [("security_review", "context")]),
    (C, "We ship XML over SOAP today.", [("legacy_format", "context")]),
    (F, "We will deliver the on-call rota by 2026-12-09.", [("training", "commitment")]),
    (C, "Please keep latency low.", []),
    (C, "Our uptime was fine last quarter.", [("sla", "context")]),
]
LOG_OK = "2026-11-21T10:02:11Z POST /hooks/intake 200 ok 84ms"
DIAG: list[tuple[str, str]] = [
    ("secret_rotation", "2026-11-21T10:02:11Z POST /hooks/intake 401 signature mismatch (key id k2, expected k3)"),
    ("secret_rotation", LOG_OK + "\n2026-11-21T14:02:11Z POST /hooks/intake 401 HMAC mismatch"),
    ("tls_expired", "2026-11-21T10:02:11Z x509: certificate has expired or is not yet valid"),
    ("ip_blocked", "2026-11-21T10:02:11Z POST /hooks/intake 403 blocked by ip policy"),
    ("ip_blocked", "2026-11-21T10:02:11Z connection refused to 10.4.0.8:443"),
    ("schema_drift", '2026-11-21T10:02:11Z POST /hooks/intake 422 missing required field "body"'),
    ("rate_limited", "2026-11-21T10:02:11Z POST /hooks/intake 429 too many requests"),
    ("upstream_timeout", "2026-11-21T10:02:11Z POST /hooks/intake 504 gateway timeout\n"
                         "2026-11-21T10:06:11Z POST /hooks/intake 502 bad gateway"),
    ("healthy", LOG_OK + "\n" + LOG_OK),
    ("inconclusive", "collector poll timeout"),
    ("secret_rotation", "2026-11-21T10:02:11Z POST /hooks/intake 429 too many requests\n"
                        "2026-11-21T10:03:11Z POST /hooks/intake 401 signature mismatch"),
    ("region_mismatch", "2026-11-21T10:02:11Z request region mismatch: served from us-east-1, contract eu"),
    ("secret_rotation", "2026-11-21T10:02:11Z POST /hooks/intake 401 token expired"),
    ("inconclusive", ""),
]
POLICY = ["rate_limit", "pii", "sso", "ip_allowlist"]


def eval_extract() -> dict[str, Any]:
    tp = fp = fn = 0
    per: dict[str, dict[str, int]] = {}
    wrong = []
    for i, (side, text, expect) in enumerate(EXTRACT):
        note = {"id": f"E{i}", "date": "2026-12-01", "side": side, "who": side, "text": text}
        got = {(it["tag"], it["kind"]) for it in extract_rules([note])}
        want = set(expect)
        for t, _ in got | want:
            per.setdefault(t, {"tp": 0, "fp": 0, "fn": 0})
        for pair in got & want:
            tp += 1
            per[pair[0]]["tp"] += 1
        for pair in got - want:
            fp += 1
            per[pair[0]]["fp"] += 1
        for pair in want - got:
            fn += 1
            per[pair[0]]["fn"] += 1
        if got != want:
            wrong.append({"text": text, "expected": sorted(want), "got": sorted(got)})
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    rows = {t: {"tp": v["tp"], "fp": v["fp"], "fn": v["fn"],
                "recall": round(v["tp"] / (v["tp"] + v["fn"]), 2) if v["tp"] + v["fn"] else None}
            for t, v in sorted(per.items())}
    return {"cases": len(EXTRACT), "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3),
            "per_tag": rows, "wrong": wrong}


def eval_diagnose() -> dict[str, Any]:
    wrong, ok = [], 0
    per: dict[str, dict[str, int]] = {}
    for truth, log in DIAG:
        got = diagnose(log)["cause"]
        row = per.setdefault(truth, {"n": 0, "hit": 0})
        row["n"] += 1
        if got == truth:
            ok += 1
            row["hit"] += 1
        else:
            wrong.append({"truth": truth, "got": got})
    return {"cases": len(DIAG), "accuracy": round(ok / len(DIAG), 3), "per_cause": per, "wrong": wrong}


def eval_validator() -> dict[str, Any]:
    cases: list[tuple[str, bool, bool]] = []
    arts = {cid: build_artifact(c) for cid, c in CUSTOMERS.items()}
    for cid, expect in (("alder", True), ("brightwave", True), ("cinder", False)):
        cases.append((f"{cid}: as generated", expect, validate(CUSTOMERS[cid], arts[cid])["ready"]))
    ok_log = [LOG_OK] * 20
    cases.append(("cinder: after secret fix, deliveries replayed ok", True,
                  validate(CUSTOMERS["cinder"], arts["cinder"], ok_log)["ready"]))
    for cid, how in (("alder", "bad_path"), ("alder", "bad_time"), ("alder", "wrong_auth"),
                     ("alder", "no_allowlist"), ("brightwave", "drop_mask"), ("brightwave", "wrong_region"),
                     ("brightwave", "bad_path"), ("brightwave", "wrong_auth"), ("cinder", "drop_mask")):
        res = validate(CUSTOMERS[cid], mutate(arts[cid], how), ok_log)
        cases.append((f"{cid}: {how}", False, res["ready"]))
    rows = [{"case": n, "expected_ready": e, "ready": r, "ok": e == r} for n, e, r in cases]
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows),
            "false_ready": sum(1 for _, e, r in cases if r and not e), "rows": rows}


def eval_playbook() -> dict[str, Any]:
    got = sorted(e["tag"] for e in mine()["playbooks"])
    return {"expected": sorted(POLICY), "got": got, "ok": got == sorted(POLICY)}


def eval_grounding() -> dict[str, Any]:
    items = bad = unsourced = 0
    for c in CUSTOMERS.values():
        plan = build_plan(c)
        for it in plan["items"]:
            items += 1
            bad += not grounded(it, c["notes"])
        unsourced += sum(not r["sources"] for r in plan["risks"])
    return {"items": items, "ungrounded": bad, "unsourced_risks": unsourced}


def run() -> dict[str, Any]:
    ex, dg, va, pb, gr = eval_extract(), eval_diagnose(), eval_validator(), eval_playbook(), eval_grounding()
    gate = (ex["f1"] >= 0.9 and dg["accuracy"] >= 0.85 and va["passed"] == va["cases"]
            and va["false_ready"] == 0 and pb["ok"] and gr["ungrounded"] == 0 and gr["unsourced_risks"] == 0)
    return {"gate_pass": gate, "extraction": ex, "diagnosis": dg, "validator": va, "playbook": pb,
            "grounding": gr,
            "note": "Cases are written alongside the rules, so this guards regressions; it is not a benchmark. "
                    "Known misses are listed, not hidden."}


if __name__ == "__main__":
    out = run()
    print(json.dumps({k: v for k, v in out.items() if k != "validator"}, indent=1))
    print("validator", out["validator"]["passed"], "/", out["validator"]["cases"],
          "false_ready", out["validator"]["false_ready"])
    raise SystemExit(0 if out["gate_pass"] else 1)
