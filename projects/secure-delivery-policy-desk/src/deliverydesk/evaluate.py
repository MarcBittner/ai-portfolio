"""Offline eval. Expected values below are typed by hand and share no code with the functions they check."""
from __future__ import annotations

import copy
import json
import sys
from typing import Any

from . import autofix, data, policy, secretscan
from .exceptions import Registry


def F(check, sev, exploitable, exposure, comp=()):
    return {"check": check, "severity": sev, "exploitable": exploitable, "exposure": exposure, "compensating": list(comp)}


POLICY_CASES = [
    ("live secret, block mode", F("secrets", "high", False, "internal"), "block", "block"),
    ("critical exploitable internet IaC, warn mode", F("iac", "critical", True, "internet"), "warn", "warn"),
    ("same finding, block mode", F("iac", "critical", True, "internet"), "block", "block"),
    ("admin-only SQL concat, block mode", F("sast", "high", False, "internal", ["admin-only route"]), "block", "pass"),
    ("critical SAST finding while report-only", F("sast", "critical", True, "internet"), "report-only", "report"),
    ("medium exploitable internet dependency, warn mode", F("deps", "medium", True, "internet"), "warn", "warn"),
    ("root container with read-only fs", F("container", "low", False, "internal", ["read-only filesystem"]), "block", "pass"),
    ("high internal exploitable dependency, block mode", F("deps", "high", True, "internal"), "block", "warn"),
    ("high exploitable internet SAST, block mode", F("sast", "high", True, "internet"), "block", "block"),
    ("SSO-gated open SSH rule", F("iac", "high", False, "internet", ["SSO-gated bastion"]), "block", "pass"),
]

EXCEPTION_CASES = [
    ("medium, 30 days, owner and reason", dict(finding="F-108", owner="lee@example.test", reason="Image is replaced in the next base-image sprint, no network path to it", expiry="2027-01-05"), "approved"),
    ("high, 30 days", dict(finding="F-102", owner="lee@example.test", reason="Admin-only report, queries use a fixed column list from config", expiry="2027-01-07"), "rejected"),
    ("high, 10 days", dict(finding="F-102", owner="lee@example.test", reason="Admin-only report, queries use a fixed column list from config", expiry="2026-12-18"), "approved"),
    ("critical finding", dict(finding="F-104", owner="maya@example.test", reason="Documents come only from our own export job, never from users", expiry="2026-12-15"), "escalated"),
    ("reason too short", dict(finding="F-108", owner="lee@example.test", reason="fine", expiry="2026-12-20"), "rejected"),
    ("owner not in directory", dict(finding="F-108", owner="nobody@example.test", reason="Image is replaced in the next base-image sprint, no network path to it", expiry="2026-12-20"), "rejected"),
    ("expiry in the past", dict(finding="F-108", owner="lee@example.test", reason="Image is replaced in the next base-image sprint, no network path to it", expiry="2026-12-01"), "rejected"),
    ("expiry not a date", dict(finding="F-108", owner="lee@example.test", reason="Image is replaced in the next base-image sprint, no network path to it", expiry="soon"), "rejected"),
    ("live secret", dict(check="secrets", severity="high", rule="aws-access-key", repo="api", owner="lee@example.test", reason="We will rotate it next quarter, nobody has seen it", expiry="2026-12-15"), "escalated"),
]

_PK = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"
_SL = "xo" + "xb-123456789012-abcdefghijklmnop"
PUSH_DIFF = f"""+++ b/app/settings.py
@@ -1,2 +1,8 @@
 import os
+SLACK = "{_SL}"
+DB_PASSWORD = "q8Zr!vL2pXw9kT4m"
+DB_PASSWORD = os.environ["DB_PASSWORD"]
+LABEL = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
+NOTE = "see runbook for the rotation procedure and owner list"
+++ b/keys/id_deploy
@@ -0,0 +1,2 @@
+{_PK}
+b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
+++ b/package-lock.json
@@ -1,1 +1,2 @@
+"integrity": "sha512-9fK2mQx7LwZ4vB8nR1sT5yU3cD6eH0aJ2gXpQw8Lm=="
"""
PUSH_WANT = {("app/settings.py", 2), ("app/settings.py", 3), ("keys/id_deploy", 1)}


def _prf(found: set, want: set) -> dict[str, float]:
    tp = len(found & want)
    p = tp / len(found) if found else 1.0
    r = tp / len(want) if want else 1.0
    return {"precision": round(p, 3), "recall": round(r, 3), "found": len(found), "wanted": len(want)}


def mutations() -> list[tuple[str, dict[str, Any]]]:
    base = autofix.propose("api", "ADV-2026-0412")["proposal"]
    out = []
    m = copy.deepcopy(base); m["files"].append(".github/workflows/ci.yml"); out.append(("edits the CI workflow", m))
    m = copy.deepcopy(base); m["required_checks"].remove("sast"); out.append(("drops a required check", m))
    m = copy.deepcopy(base); m["auto_merge"] = True; out.append(("auto-merge on a change that needs review", m))
    m = copy.deepcopy(base); m["rollback"] = ""; out.append(("no rollback step", m))
    m = copy.deepcopy(base); m["bump"] = "patch"; m["to"] = "3.0.0"; out.append(("bump label hides a major change", m))
    m = copy.deepcopy(base); m["regression_test"] = ""; out.append(("no regression test", m))
    return out


def run() -> dict[str, Any]:
    pol = []
    for name, f, mode, want in POLICY_CASES:
        modes = dict.fromkeys(data.CHECKS, mode)
        got = policy.decide(f, modes)["action"]
        pol.append({"case": name, "want": want, "got": got, "ok": got == want})

    found = {(x["file"], x["line"]) for x in secretscan.scan_diff(PUSH_DIFF)}
    sd = secretscan.scan_diff(secretscan.SAMPLE_DIFF)
    sample_found = {(x["file"], x["line"]) for x in sd}
    sample_want = {("config/storage.py", 12), ("scripts/deploy.sh", 2)}
    naive = set(secretscan.naive_scan(PUSH_DIFF)) | set(secretscan.naive_scan(secretscan.SAMPLE_DIFF))
    scan = _prf(found | sample_found, PUSH_WANT | sample_want)
    naive_m = _prf(naive, PUSH_WANT | sample_want)

    exc = []
    for name, req, want in EXCEPTION_CASES:
        got = Registry().request(req)["status"]
        exc.append({"case": name, "want": want, "got": got, "ok": got == want})

    fixes = [{"case": c, "refused": bool(autofix.validate(p)), "ok": bool(autofix.validate(p))} for c, p in mutations()]
    clean = [autofix.propose(r, a) for r, a in (("api", "ADV-2026-0412"), ("worker", "ADV-2026-0377"), ("assistant-service", "ADV-2026-0501"))]
    clean_ok = all(c["proposal"] and not c["violations"] for c in clean)
    bump = {c["proposal"]["repo"]: c["proposal"]["bump"] for c in clean}
    text_ok = autofix.check_text("Bumps fastcsv-lite 2.3.1 to 2.3.5 for ADV-2026-0412.", clean[0]["proposal"]) and not autofix.check_text("Bumps to 2.4.0 for ADV-2026-0412 (2.3.5).", clean[0]["proposal"])

    sast = policy.promote("sast", "block")
    sast_tuned = policy.promote("sast", "block", suppress=frozenset({"hardcoded-test-token"}))
    iac = policy.promote("iac", "block")
    rollout = {"sast": sast["verdict"], "sast after suppression": sast_tuned["verdict"], "iac": iac["verdict"]}
    rollout_ok = rollout == {"sast": "stay and tune", "sast after suppression": "promote", "iac": "promote"}

    gate = (all(x["ok"] for x in pol) and all(x["ok"] for x in exc) and all(x["ok"] for x in fixes) and clean_ok and text_ok and rollout_ok
            and scan["precision"] == 1.0 and scan["recall"] == 1.0 and bump == {"api": "patch", "worker": "major", "assistant-service": "patch"})
    return {"gate_pass": gate, "policy": {"passed": sum(x["ok"] for x in pol), "cases": len(pol), "rows": pol},
            "secret_scan": {"scanner": scan, "naive_long_string_regex": naive_m},
            "exceptions": {"passed": sum(x["ok"] for x in exc), "cases": len(exc), "rows": exc},
            "fix_validator": {"refused": sum(x["ok"] for x in fixes), "mutations": len(fixes), "rows": fixes, "clean_proposals_ok": clean_ok, "bumps": bump, "model_text_check_ok": text_ok},
            "rollout_simulation": {**rollout, "sast_before": sast["after"], "sast_tuned": sast_tuned["after"]},
            "note": "Policy, exception and validator expectations are typed by hand. The rollout simulation uses 60 synthetic recorded builds."}


if __name__ == "__main__":
    res = run()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["gate_pass"] else 1)
