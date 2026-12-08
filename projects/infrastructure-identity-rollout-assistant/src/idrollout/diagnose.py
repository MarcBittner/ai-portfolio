"""Diagnosis of a deployed configuration: causes from static checks, corroborated by failed samples, with verified fixes."""

from __future__ import annotations

import copy
import difflib

from .plan import Inventory, dump, generate
from .validate import CAUSES, FEEDBACK, Report, validate

SAMPLE_REASONS = {
    "SSO_CLAIM_MISMATCH": {"no_claim"},
    "GROUP_UNMAPPED": {"no_mapping"},
    "K8S_PRINCIPAL_MISSING": {"k8s_forbidden"},
    "TTL_OVER_POLICY": {"certificate_still_valid"},
    "AGENT_MISSING": {"no_agent"},
    "AGENT_UNREACHABLE": {"unreachable"},
    "MACHINE_STATIC_CRED": {"static_credential_accepted"},
}


def _role(cfg: dict, name: str) -> dict | None:
    return next((r for r in cfg.get("roles") or [] if r.get("name") == name), None)


def _replace(items: list, key: str, name: str, new: dict | None):
    for i, it in enumerate(items):
        if it.get(key) == name:
            if new is None:
                del items[i]
            else:
                items[i] = copy.deepcopy(new)
            return
    if new is not None:
        items.append(copy.deepcopy(new))


def _entry(role: dict | None, res: str) -> dict | None:
    return next((e for e in (role or {}).get("access") or [] if e.get("resource") == res), None)


def apply_fix(cfg: dict, gen: dict, code: str, refs: list[str]) -> dict:
    """Patch only the paths named by the findings of one cause, taking the value from the generated configuration."""
    out = copy.deepcopy(cfg)
    for ref in refs:
        parts = ref.split(".")
        if code == "SSO_CLAIM_MISMATCH":
            out["sso"]["claim"] = gen["sso"]["claim"]
        elif code == "GROUP_UNMAPPED":
            group = parts[2]
            out["sso"].setdefault("mappings", {})[group] = list(gen["sso"]["mappings"].get(group, []))
            if _role(out, group) is None and _role(gen, group):
                out.setdefault("roles", []).append(copy.deepcopy(_role(gen, group)))
        elif code in ("TTL_OVER_POLICY", "MFA_OFF_PROD") and parts[0] == "roles":
            field_name = parts[2]
            if (role := _role(out, parts[1])) and (want := _role(gen, parts[1])):
                role[field_name] = want[field_name]
        elif code in ("TTL_OVER_POLICY", "MACHINE_STATIC_CRED") and parts[0] == "machines":
            out.setdefault("machines", [])
            _replace(out["machines"], "name", parts[1], next((m for m in gen["machines"] if m["name"] == parts[1]), None))
        elif code in ("K8S_PRINCIPAL_MISSING", "STANDING_PROD_ADMIN"):
            have, want = _entry(_role(out, parts[1]), parts[3]), _entry(_role(gen, parts[1]), parts[3])
            if have and want:
                key = "principal" if code == "K8S_PRINCIPAL_MISSING" else "via"
                if key in want:
                    have[key] = want[key]
                else:
                    have.pop(key, None)
        elif code == "WILDCARD_SCOPE":
            role = _role(out, parts[1])
            if role:
                role["access"] = [e for e in role.get("access") or [] if e.get("resource") != "*"]
        elif code in ("AGENT_MISSING", "AGENT_UNREACHABLE"):
            out.setdefault("agents", [])
            _replace(out["agents"], "resource", parts[1], next((a for a in gen["agents"] if a["resource"] == parts[1]), None))
    return out


def _sample_text(r: dict) -> str:
    return f"{r['who']} {r['kind']} {r['resource']}: expected {r['expect']}, got {r['outcome']} ({r['reason']})"


def diagnose(deployed: dict, inv: Inventory, report: Report | None = None) -> list[dict]:
    gen = generate(inv)
    report = report or validate(deployed, inv)
    by_code: dict[str, list[dict]] = {}
    for issue in report.issues:
        by_code.setdefault(issue["code"], []).append(issue)
    failed = report.failed_samples
    linked: dict[str, list[dict]] = {c: [] for c in by_code}
    unexplained = []
    for r in failed:
        home = next((c for c, reasons in SAMPLE_REASONS.items() if r["reason"] in reasons and c in by_code), None)
        if home is None and r["reason"] == "granted" and r["expect"] == "deny":
            home = next((c for c in ("STANDING_PROD_ADMIN", "WILDCARD_SCOPE") if c in by_code
                         and (c == "WILDCARD_SCOPE" or r["level"] == "admin")), None)
        if home:
            linked[home].append(r)
        else:
            unexplained.append(r)
    out = []
    for code in CAUSES:
        if code not in by_code:
            continue
        refs = [i["evidence"][0]["ref"] for i in by_code[code]]
        evidence = [e for i in by_code[code] for e in i["evidence"]]
        evidence += [{"kind": "sample", "ref": r["id"], "text": _sample_text(r)} for r in linked[code]]
        fixed = apply_fix(deployed, gen, code, refs)
        after = validate(fixed, inv)
        verified = (code not in after.codes() and after.codes() <= report.codes()
                    and {r["id"] for r in after.failed_samples} <= {r["id"] for r in failed})
        out.append({"code": code, "title": CAUSES[code][0], "impact": CAUSES[code][1], "evidence": evidence,
                    "refs": refs, "feedback": FEEDBACK[code],
                    "fix": {"summary": f"Replace {', '.join(sorted(set(refs)))} with the generated value",
                            "verified": verified}})
    if unexplained:
        out.append({"code": "UNEXPLAINED", "title": "Recorded samples fail without a matching configuration fault",
                    "impact": "Needs a person: the validator cannot name the cause.",
                    "evidence": [{"kind": "sample", "ref": r["id"], "text": _sample_text(r)} for r in unexplained],
                    "refs": [], "feedback": "", "fix": {"summary": "none proposed", "verified": False}})
    return out


def fix_all(deployed: dict, inv: Inventory, diagnoses: list[dict]) -> tuple[dict, Report]:
    gen = generate(inv)
    fixed = deployed
    for d in diagnoses:
        if d["code"] != "UNEXPLAINED":
            fixed = apply_fix(fixed, gen, d["code"], d["refs"])
    return fixed, validate(fixed, inv)


def diff(before: dict, after: dict) -> list[str]:
    return [ln for ln in difflib.unified_diff(dump(before).splitlines(), dump(after).splitlines(), "deployed", "proposed",
                                              lineterm="", n=2)]
