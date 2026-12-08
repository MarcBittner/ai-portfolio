"""Policy-as-code: each rule is a plain function over a state and returns findings with the numbers that triggered it.

`controls` maps a rule to the framework requirements it supports; the mapping is a convenience for the evidence pack, not an audit opinion."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .aws import State

MIN_BACKUP_DAYS = 7
MAX_TRANSCRIPT_RETENTION_DAYS = 30
MAX_SECRET_ROTATION_DAYS = 90
PUBLIC_PORTS = {443, 3478, 7881, 50000}
SLA_DAYS = {"critical": 7, "high": 30, "medium": 90}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    controls: tuple[str, ...]
    check: Callable[[State], list[dict]]


def _of(s: State, type_: str):
    return [(rid, r) for rid, r in s.items() if r["type"] == type_]


def s3_public_exposure(s: State) -> list[dict]:
    return [{"resource": rid, "evidence": {"data_class": b["data_class"], "tenant": b["tenant"] or "none"}}
            for rid, b in _of(s, "aws_s3_bucket") if not b["public_access_block"] and not b.get("approved_public")]


def s3_recording_encryption(s: State) -> list[dict]:
    out = []
    for rid, b in _of(s, "aws_s3_bucket"):
        key = s.get(b["kms_key"] or "")
        if b["data_class"] == "customer-media" and (b["encryption"] != "kms" or key is None):
            out.append({"resource": rid, "evidence": {"encryption": b["encryption"], "tenant": b["tenant"]}})
    return out


def s3_hygiene(s: State) -> list[dict]:
    out = []
    for rid, b in _of(s, "aws_s3_bucket"):
        if b["data_class"] != "customer-media":
            continue
        missing = [n for n, ok in (("versioning", b["versioning"]), ("access logging", b["access_logging"])) if not ok]
        if missing:
            out.append({"resource": rid, "evidence": {"missing_controls": missing, "tenant": b["tenant"]}})
    return out


def db_session_data(s: State) -> list[dict]:
    out = []
    for rid, d in _of(s, "aws_db_instance"):
        if d["data_class"] != "customer-data":
            continue
        bad = [n for n, fail in (("not encrypted", not d["encrypted"]), ("publicly accessible", d["publicly_accessible"]), (f"backups under {MIN_BACKUP_DAYS} days", d["backup_days"] < MIN_BACKUP_DAYS)) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad, "backup_days": d["backup_days"]}})
    return out


def sg_open_ingress(s: State) -> list[dict]:
    out = []
    for rid, g in _of(s, "aws_security_group"):
        bad = [i["port"] for i in g["ingress"] if i["cidr"] == "0.0.0.0/0" and not (g.get("public_ok") and i["port"] in PUBLIC_PORTS)]
        if bad:
            attached = sum(1 for _, d in _of(s, "aws_db_instance") if d["security_group"] == rid)
            out.append({"resource": rid, "evidence": {"open_ports": bad, "databases_behind": attached}})
    return out


def iam_wildcard(s: State) -> list[dict]:
    out = []
    for rid, r in _of(s, "aws_iam_role"):
        if r["break_glass"] and r["mfa_required"]:
            continue
        wide = [st for st in r["statements"] if st["effect"] == "Allow" and ("*" in st["actions"] or "*" in st["resources"])]
        if wide:
            out.append({"resource": rid, "evidence": {"statements": len(wide), "actions": sorted({a for st in wide for a in st["actions"]})}})
    return out


def iam_cross_tenant(s: State) -> list[dict]:
    out = []
    bucket_tenant = {rid: b["tenant"] for rid, b in _of(s, "aws_s3_bucket") if b["tenant"]}
    for rid, r in _of(s, "aws_iam_role"):
        for st in r["statements"]:
            if st["effect"] != "Allow" or st["tenant_tag_condition"]:
                continue
            reach = sorted({bucket_tenant[x] for x in st["resources"] if x in bucket_tenant})
            allowed = {r["tenant"]} if r["tenant"] else set()
            if len(reach) > 1 or (reach and set(reach) - allowed):
                out.append({"resource": rid, "evidence": {"tenants_reachable": reach, "own_tenant": r["tenant"] or "none", "tag_condition": False}})
                break
    return out


def iam_env_separation(s: State) -> list[dict]:
    prod = {rid for rid, r in s.items() if r["type"] in ("aws_eks_cluster", "aws_db_instance", "aws_secretsmanager_secret") or (r["type"] == "aws_s3_bucket" and r["data_class"] == "customer-media")}
    out = []
    for rid, r in _of(s, "aws_iam_role"):
        if r["env"] != "staging":
            continue
        reach = sorted({x for st in r["statements"] if st["effect"] == "Allow" for x in st["resources"] if x in prod or x == "*"})
        if reach:
            out.append({"resource": rid, "evidence": {"env": "staging", "prod_resources": reach}})
    return out


def trail_coverage(s: State) -> list[dict]:
    out = []
    for rid, t in _of(s, "aws_cloudtrail"):
        bad = [n for n, fail in (("single region", not t["multi_region"]), ("no log file validation", not t["log_validation"])) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad}})
    return out


def k8s_hardening(s: State) -> list[dict]:
    out = []
    for rid, c in _of(s, "aws_eks_cluster"):
        bad = [n for n, fail in (("API server open to the world", "0.0.0.0/0" in c["public_endpoint_cidrs"]), ("secrets not encrypted with a customer key", not c["secrets_kms"]), ("control-plane audit logs off", not c["audit_logs"])) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad, "region": c["region"]}})
    return out


def kms_rotation(s: State) -> list[dict]:
    return [{"resource": rid, "evidence": {"purpose": k["purpose"], "rotation": False}} for rid, k in _of(s, "aws_kms_key") if not k["rotation"]]


def provider_secret(s: State) -> list[dict]:
    out = []
    for rid, k in _of(s, "aws_secretsmanager_secret"):
        bad = [n for n, fail in (("no rotation" if k["rotation_days"] == 0 else f"rotation over {MAX_SECRET_ROTATION_DAYS} days", k["rotation_days"] == 0 or k["rotation_days"] > MAX_SECRET_ROTATION_DAYS),
                                 ("copied into a plain environment variable", k["plaintext_in_env"]), ("no customer key", not k["kms_key"])) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad, "rotation_days": k["rotation_days"], "tenants_served": k["tenants_served"]}})
    return out


def transcript_logs(s: State) -> list[dict]:
    out = []
    for rid, g in _of(s, "aws_cloudwatch_log_group"):
        if g["contains"] != "transcripts":
            continue
        bad = [n for n, fail in (("no retention limit" if g["retention_days"] == 0 else f"retention over {MAX_TRANSCRIPT_RETENTION_DAYS} days", g["retention_days"] == 0 or g["retention_days"] > MAX_TRANSCRIPT_RETENTION_DAYS),
                                 ("no customer key", not g["kms_key"]), ("spoken card numbers and names not redacted", not g["redaction"])) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad, "retention_days": g["retention_days"]}})
    return out


def agent_injection_guard(s: State) -> list[dict]:
    return [{"resource": rid, "evidence": {"guardrail": f["guardrail"], "ingests": f["ingests"], "tools": len(f["tools"])}}
            for rid, f in _of(s, "kubernetes_deployment") if f["ingests"] == "caller-speech" and f["guardrail"] != "block"]


RULES: dict[str, Rule] = {r.id: r for r in (
    Rule("s3-public-exposure", "Bucket without a public access block and not an approved public site", "critical", ("PCI-DSS 1.4", "ISO 27001 A.8.3"), s3_public_exposure),
    Rule("sg-open-ingress", "Security group open to the world on a non-media port", "critical", ("PCI-DSS 1.3", "ISO 27001 A.8.20"), sg_open_ingress),
    Rule("iam-cross-tenant", "Role can read another tenant's recordings without a tenant condition", "critical", ("PCI-DSS 7.2", "ISO 27001 A.8.3", "SOC 2 CC6.3"), iam_cross_tenant),
    Rule("iam-wildcard", "Role with a wildcard allow that is not a MFA-protected break-glass role", "high", ("PCI-DSS 7.2", "ISO 27001 A.8.2"), iam_wildcard),
    Rule("iam-env-separation", "Staging role can reach production resources", "high", ("PCI-DSS 6.5.3", "ISO 27001 A.8.31"), iam_env_separation),
    Rule("k8s-hardening", "Kubernetes cluster with an open API server, unencrypted secrets or no audit logs", "high", ("PCI-DSS 1.3", "PCI-DSS 10.2", "ISO 27001 A.8.15"), k8s_hardening),
    Rule("s3-recording-encryption", "Recording bucket not encrypted with a customer-managed key", "high", ("PCI-DSS 3.5", "ISO 27001 A.8.24"), s3_recording_encryption),
    Rule("db-session-data", "Session database unencrypted, public or thinly backed up", "high", ("PCI-DSS 3.5", "ISO 27001 A.8.13"), db_session_data),
    Rule("cloudtrail-coverage", "Audit trail not multi-region or without log file validation", "high", ("PCI-DSS 10.2", "ISO 27001 A.8.15"), trail_coverage),
    Rule("provider-secret", "Model-provider key not rotated, in a plain variable or without a customer key", "high", ("PCI-DSS 3.6", "ISO 27001 A.8.24"), provider_secret),
    Rule("agent-transcript-logs", "Call transcripts kept too long, unencrypted or not redacted", "high", ("PCI-DSS 3.4", "PCI-DSS 3.5", "ISO 27001 A.8.11"), transcript_logs),
    Rule("agent-injection-guard", "Voice agent reads caller speech without a blocking injection guardrail", "high", ("ISO 27001 A.8.28", "SOC 2 CC6.8"), agent_injection_guard),
    Rule("s3-hygiene", "Recording bucket without versioning or access logging", "medium", ("PCI-DSS 10.2", "ISO 27001 A.8.15"), s3_hygiene),
    Rule("kms-rotation", "Customer key without annual rotation", "medium", ("PCI-DSS 3.6", "ISO 27001 A.8.24"), kms_rotation),
)}
ORDER = {"critical": 0, "high": 1, "medium": 2}


def evaluate(s: State) -> list[dict]:
    out = []
    for rule in RULES.values():
        for f in rule.check(s):
            out.append({"id": f"{rule.id}:{f['resource']}", "rule": rule.id, "severity": rule.severity, "title": rule.title, "controls": list(rule.controls),
                        "fix_within_days": SLA_DAYS[rule.severity], "region": s[f["resource"]].get("region", "global"), **f})
    return sorted(out, key=lambda f: (ORDER[f["severity"]], f["id"]))
