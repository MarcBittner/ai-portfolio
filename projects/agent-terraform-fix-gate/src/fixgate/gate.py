"""The gate: every decision here is plain code. A model only ever drafts."""

from __future__ import annotations

import json
import re

from . import hcl
from .catalog import NESTED, ROLES, SCHEMA

CHECKS = [
    ("exists", "Every resource and argument exists in the provider"),
    ("iam", "No permission wider than the job needs"),
    ("defaults", "No unsafe default left in place"),
    ("secrets", "No secret or long-lived key in code"),
    ("scope", "Only the resources this finding is about"),
]

SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30}")


def _f(check: str, where: str, problem: str, ask: str) -> dict:
    return {"check": check, "where": where, "problem": problem, "ask": ask}


def _one(blocks, key):
    v = blocks.get(key)
    return v[0] if isinstance(v, list) and v and isinstance(v[0], dict) else {}


def _exists(r: dict, where: str) -> list[dict]:
    known = SCHEMA.get(r["type"])
    if known is None:
        return [_f("exists", where, f"There is no resource type {r['type']} in the provider catalog.", "Use a real resource type. Do not guess names.")]
    out = []
    for key, val in r["args"].items():
        if key not in known:
            out.append(_f("exists", where, f"{r['type']} has no argument called {key}.", f"Remove {key} or use one that exists."))
        elif key in NESTED:
            for item in val if isinstance(val, list) else [val]:
                for sub in item if isinstance(item, dict) else []:
                    if sub not in NESTED[key]:
                        out.append(_f("exists", where, f"The {key} block has no argument called {sub}.", f"Remove {sub} or use one that exists."))
    return out


def _iam(r: dict, where: str, needs: set[str]) -> list[dict]:
    a = r["args"]
    out = []
    member = str(a.get("member", ""))
    if member in ("allUsers", "allAuthenticatedUsers"):
        out.append(_f("iam", where, f"Grants access to {member}, which means anyone on the internet.", "Name one service account or group."))
    role = a.get("role")
    if r["type"].startswith("google_") and r["type"].endswith("_iam_member") and role:
        perms = ROLES.get(role)
        if perms is None:
            out.append(_f("exists", where, f"There is no role called {role}.", "Use a predefined role that exists."))
        elif "*" in perms:
            out.append(_f("iam", where, f"{role} can change almost anything in the project.", "Grant only the roles the usage log supports."))
        else:
            extra = sorted(perms - needs)
            if extra:
                shown = ", ".join(extra[:3]) + (f" and {len(extra) - 3} more" if len(extra) > 3 else "")
                out.append(_f("iam", where, f"{role} also grants {shown}, which this workload never used in 90 days.", "Pick the narrower role."))
    if r["type"] == "aws_iam_role_policy":
        try:
            statements = json.loads(a.get("policy", ""))["Statement"]
            for s in statements:
                acts = s["Action"] if isinstance(s["Action"], list) else [s["Action"]]
                wild = [x for x in acts if "*" in x]
                extra = sorted(set(acts) - needs - set(wild))
                if wild:
                    out.append(_f("iam", where, f"The policy uses a wildcard: {', '.join(wild)}.", "List the exact actions."))
                if extra:
                    out.append(_f("iam", where, f"Grants {', '.join(extra)}, never used in 90 days.", "Drop the unused actions."))
                if s.get("Resource") == "*":
                    out.append(_f("iam", where, "The policy applies to every resource.", "Name the bucket or queue it is for."))
        except (ValueError, KeyError, TypeError):
            out.append(_f("iam", where, "The policy is not readable JSON, so its reach cannot be checked.", "Write the policy as a JSON string."))
    return out


def _defaults(r: dict, where: str) -> list[dict]:
    a = r["args"]
    out = []

    def need(ok: bool, problem: str, ask: str) -> None:
        if not ok:
            out.append(_f("defaults", where, problem, ask))

    if r["type"] == "google_storage_bucket":
        need(a.get("public_access_prevention") == "enforced", "Public access prevention is not enforced.", 'Set public_access_prevention = "enforced".')
        need(a.get("uniform_bucket_level_access") is True, "Per-object access lists are still allowed.", "Set uniform_bucket_level_access = true.")
    if r["type"] == "google_container_cluster":
        need(_one(a, "private_cluster_config").get("enable_private_nodes") is True, "Nodes get public IP addresses.", "Add private_cluster_config with enable_private_nodes = true.")
        need(bool(_one(a, "workload_identity_config").get("workload_pool")), "Pods borrow the node's identity (no workload identity).", "Add workload_identity_config with a workload_pool.")
        need(a.get("enable_autopilot") is True or _one(a, "network_policy").get("enabled") is True, "Any pod can talk to any pod (no network policy).", "Turn on network_policy or Autopilot.")
        need(_one(a, "binary_authorization").get("evaluation_mode") == "PROJECT_SINGLETON_POLICY_ENFORCE", "Unsigned container images can run.", "Enforce Binary Authorization.")
        need(a.get("deletion_protection") is not False, "Deletion protection is switched off.", "Leave deletion_protection on.")
    if r["type"] == "google_iam_workload_identity_pool_provider":
        need("repository" in str(a.get("attribute_condition", "")), "Any repository on the CI service could sign in.", "Add an attribute_condition that names the repository.")
    return out


def _secrets(r: dict, where: str, text: str) -> list[dict]:
    out = []
    if r["type"] == "google_service_account_key":
        out.append(_f("secrets", where, "Creates a long-lived service account key, which ends up in Terraform state.", "Use workload identity federation."))
    if SECRET.search(json.dumps(r["args"])):
        out.append(_f("secrets", where, "A credential is written into the code.", "Remove it and rotate it."))
    return out


def review(text: str, finding: dict) -> dict:
    try:
        resources = hcl.parse(text)
    except hcl.BadHCL as exc:
        findings = [_f("exists", "draft", f"The draft is not valid Terraform: {exc}.", "Return only resource blocks.")]
        return _result(findings, [])
    findings: list[dict] = []
    needs = set(finding["needs"])
    for r in resources:
        where = f"{r['type']}.{r['name']}"
        findings += _exists(r, where)
        findings += _iam(r, where, needs)
        findings += _defaults(r, where)
        findings += _secrets(r, where, text)
        if r["type"] in SCHEMA and r["type"] not in finding["allowed_types"]:
            findings.append(_f("scope", where, f"This finding is about {finding['short']}. A {r['type']} was not asked for.", "Remove it; raise it as its own change."))
    missing = [t for t in finding["required_types"] if t not in {r["type"] for r in resources}]
    for t in missing:
        findings.append(_f("scope", "draft", f"The fix is incomplete: it has no {t}.", f"Add the {t}."))
    return _result(findings, [f"{r['type']}.{r['name']}" for r in resources])


def _result(findings: list[dict], resources: list[str]) -> dict:
    failed = {f["check"] for f in findings}
    return {
        "verdict": "blocked" if findings else "ready for the owning team",
        "findings": findings,
        "checks": [{"id": i, "title": t, "passed": i not in failed} for i, t in CHECKS],
        "resources": resources,
    }
