"""The CI/CD gate: drift check, compliance scan, policy decision, deploy readiness."""

from __future__ import annotations

from pathlib import Path

from . import compliance, drift
from .estate import BY_ID, INJECTIONS, MODULES, STATE

ROOT = Path(__file__).resolve().parents[2]


class FixError(ValueError):
    pass


def ci_template() -> str:
    return (ROOT / "pipelines" / "ci.yml").read_text()


def run(active: list[str]) -> dict:
    d = drift.check(active)
    c = compliance.evaluate(active)
    drift_ok = d["clean"]
    passed = drift_ok and c["passed"]
    reasons = []
    if not drift_ok:
        reasons.append(f"{len(d['findings'])} drift finding(s) must be reconciled to code")
    if not c["passed"]:
        reasons.append(f"{c['blocking']} high compliance finding(s) block the release")
    tf_files = len(list((ROOT / "infra").rglob("*.tf")))
    stages = [
        {"name": "terraform fmt -check -recursive infra", "status": "pass",
         "detail": f"{tf_files} files, {len(MODULES)} modules"},
        {"name": "terraform validate", "status": "pass",
         "detail": f"{len(STATE)} resources parsed from the reviewed configuration"},
        {"name": "terraform plan (drift against live)", "status": "pass" if drift_ok else "fail",
         "detail": "no changes; configuration matches the estate" if drift_ok else f"{len(d['findings'])} resource(s) drifted or unmanaged"},
        {"name": "compliance scan (HIPAA / SOC 2 / ISO 27001)", "status": "pass" if c["passed"] else "fail",
         "detail": f"{len(c['findings'])} finding(s), {c['blocking']} blocking; {c['checked']} resources checked"},
        {"name": "policy gate (OPA / Conftest)", "status": "pass" if passed else "blocked",
         "detail": "all required controls satisfied" if passed else "; ".join(reasons)},
        {"name": "sign image (cosign) and sync via Argo CD", "status": "ready" if passed else "skipped",
         "detail": "deploy may start with canary or blue-green" if passed else "blocked until the gate is green"},
    ]
    return {
        "drift": d, "compliance": c, "stages": stages,
        "gate": {"passed": passed, "reason": "; ".join(reasons) or "drift clean and compliance gate green"},
        "summary": {
            "drift_findings": len(d["findings"]), "drift_clean": drift_ok,
            "compliance_findings": len(c["findings"]), "compliance_blocking": c["blocking"],
            "compliance_passed": c["passed"],
        },
    }


def fix(active: list[str], finding_id: str) -> dict:
    drift.check(active)
    inj_id = None
    if finding_id in BY_ID:
        inj_id = finding_id
    else:
        c = compliance.evaluate(active)
        hit = next((f for f in c["findings"] if f["id"] == finding_id), None)
        if hit and hit.get("caused_by"):
            inj_id = hit["caused_by"]
    if not inj_id or inj_id not in active:
        raise FixError("no safe automated fix for that finding; a person has to decide")
    new_active = [a for a in active if a != inj_id]
    inj = BY_ID[inj_id]
    rem = inj["remediation"]
    return {
        "fixed": inj_id,
        "active": new_active,
        "remediation": rem,
        "message": f"{inj['label']}: {rem['text']}",
        "pipeline": run(new_active),
    }


def estate_info() -> dict:
    return {
        "modules": [
            {"name": name or "root", "source": mod["source"], "resources": len(mod["resources"]), "variables": len(mod["variables"])}
            for name, mod in sorted(MODULES.items())
        ],
        "resources": [{"addr": r["addr"], "type": r["type"], "module": r["module"], "file": r["file"]} for r in STATE],
        "injections": [{"id": i["id"], "label": i["label"], "severity": i["severity"], "addr": i["addr"]} for i in INJECTIONS],
        "default_active": [i["id"] for i in INJECTIONS],
        "ci_template": ci_template(),
    }
