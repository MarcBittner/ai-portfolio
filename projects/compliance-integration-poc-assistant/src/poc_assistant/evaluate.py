"""Offline eval: diagnosis accuracy per cause, validator cases (no false 'ready'), coverage numbers, risk sources."""

from __future__ import annotations

import json
from typing import Any

from .catalog import TESTS
from .data import get_customer
from .diagnose import CAUSES, diagnose
from .evalset import LOGS
from .integrate import build_artifact, validate
from .plan import build_plan

EXPECTED_COVERAGE = {
    ("meridian", "soc2"): 71, ("meridian", "iso27001"): 86,
    ("tallgrass", "hipaa"): 40, ("tallgrass", "soc2"): 43,
    ("harborview", "soc2"): 71, ("harborview", "iso27001"): 71,
}
EXPECTED_VALIDATED = {("harborview", "soc2"): 57}
ACCURACY_GATE = 0.9


def _diagnosis() -> dict[str, Any]:
    per: dict[str, dict[str, int]] = {c: {"n": 0, "tp": 0, "pred": 0} for c in CAUSES}
    wrong = []
    for truth, log in LOGS:
        got = diagnose(log)["cause"]
        per[truth]["n"] += 1
        per[got]["pred"] += 1
        if got == truth:
            per[truth]["tp"] += 1
        else:
            wrong.append({"truth": truth, "got": got})
    out = {}
    for k, v in per.items():
        if v["n"] or v["pred"]:
            out[k] = {
                "n": v["n"],
                "recall": round(v["tp"] / v["n"], 2) if v["n"] else None,
                "precision": round(v["tp"] / v["pred"], 2) if v["pred"] else None,
            }
    ok = len(LOGS) - len(wrong)
    return {"cases": len(LOGS), "accuracy": round(ok / len(LOGS), 3), "per_cause": out, "wrong": wrong}


def _mutate(kind: str) -> tuple[dict[str, Any], dict[str, Any]]:
    c = get_customer("meridian")
    art = build_artifact(c)
    if kind == "write scope added":
        art["connectors"][0]["permissions"].append("s3:PutBucketPolicy")
    elif kind == "customer approved fewer permissions":
        c["granted"]["aws"].remove("iam:GetCredentialReport")
    elif kind == "permission dropped from the request":
        art["connectors"][0]["permissions"].remove("cloudtrail:GetTrailStatus")
    elif kind == "recorded sample missing":
        del c["samples"]["okta.users"]
    elif kind == "recorded sample malformed":
        c["samples"]["aws.s3_buckets"] = {"status": 200, "body": [{"bucket": "x"}]}
    elif kind == "connector not in the stack":
        c["systems"] = [s for s in c["systems"] if s["connector"] != "jamf"]
    elif kind == "check from another connector":
        art["connectors"][0]["tests"].append("okta.mfa_policy")
    return c, art


def _validator() -> dict[str, Any]:
    rows, false_ready = [], 0
    for cid, expect in (("meridian", True), ("tallgrass", True), ("harborview", False)):
        c = get_customer(cid)
        got = validate(c, build_artifact(c))["ready"]
        rows.append({"case": f"{cid} as recorded", "expected_ready": expect, "ready": got, "ok": got == expect})
        false_ready += int(got and not expect)
    for kind in (
        "write scope added", "customer approved fewer permissions", "permission dropped from the request",
        "recorded sample missing", "recorded sample malformed", "connector not in the stack",
        "check from another connector",
    ):
        c, art = _mutate(kind)
        got = validate(c, art)["ready"]
        rows.append({"case": f"meridian: {kind}", "expected_ready": False, "ready": got, "ok": not got})
        false_ready += int(got)
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "false_ready": false_ready, "rows": rows}


def _coverage() -> dict[str, Any]:
    rows = []
    for (cid, fw), pct in EXPECTED_COVERAGE.items():
        c = get_customer(cid)
        got = next(x for x in build_plan(c)["coverage"] if x["framework"] == fw)["pct"]
        rows.append({"case": f"{cid} {fw} potential", "expected": pct, "got": got, "ok": got == pct})
    for (cid, fw), pct in EXPECTED_VALIDATED.items():
        c = get_customer(cid)
        got = next(x for x in validate(c, build_artifact(c))["coverage"] if x["framework"] == fw)["pct"]
        rows.append({"case": f"{cid} {fw} validated", "expected": pct, "got": got, "ok": got == pct})
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "rows": rows}


def _risks() -> dict[str, Any]:
    total = unsourced = 0
    for cid in ("meridian", "tallgrass", "harborview"):
        for r in build_plan(get_customer(cid))["risks"]:
            total += 1
            unsourced += int(not r["sources"])
    c = get_customer("harborview")
    ids = {r["id"] for r in build_plan(c)["risks"]}
    return {"risks": total, "unsourced": unsourced, "scp_and_saml_found": {"scp", "saml"} <= ids}


def run() -> dict[str, Any]:
    d, v, cv, r = _diagnosis(), _validator(), _coverage(), _risks()
    gate = (
        d["accuracy"] >= ACCURACY_GATE
        and v["false_ready"] == 0
        and v["passed"] == v["cases"]
        and cv["passed"] == cv["cases"]
        and r["unsourced"] == 0
        and r["scp_and_saml_found"]
    )
    return {
        "gate_pass": gate,
        "diagnosis": d,
        "validator": v,
        "coverage": cv,
        "risks": r,
        "checks_in_catalog": len(TESTS),
        "note": "Cases are authored alongside the rules: a regression guard, not a benchmark.",
    }


if __name__ == "__main__":
    res = run()
    print(json.dumps({k: v for k, v in res.items() if k != "diagnosis"}, indent=1))
    print("diagnosis accuracy", res["diagnosis"]["accuracy"], "wrong:", res["diagnosis"]["wrong"])
    raise SystemExit(0 if res["gate_pass"] else 1)
