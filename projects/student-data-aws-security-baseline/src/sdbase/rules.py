"""Policy-as-code: each rule is a plain function over a state and returns findings with the numbers that triggered it.

`controls` maps a rule to the obligations it supports; the mapping is a convenience for the dashboard, not legal advice."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .aws import State

MIN_BACKUP_DAYS = 7
MAX_PROMPT_RETENTION_DAYS = 30
PUBLIC_PORTS = {80, 443}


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
    return [{"resource": rid, "evidence": {"data_class": b["data_class"], "district": b["district"] or "none"}}
            for rid, b in _of(s, "aws_s3_bucket") if not b["public_access_block"] and not b.get("approved_public")]


def s3_student_encryption(s: State) -> list[dict]:
    out = []
    for rid, b in _of(s, "aws_s3_bucket"):
        key = s.get(b["kms_key"] or "")
        if b["data_class"] == "student-pii" and (b["encryption"] != "kms" or key is None):
            out.append({"resource": rid, "evidence": {"encryption": b["encryption"], "district": b["district"]}})
    return out


def s3_hygiene(s: State) -> list[dict]:
    out = []
    for rid, b in _of(s, "aws_s3_bucket"):
        if b["data_class"] != "student-pii":
            continue
        missing = [n for n, ok in (("versioning", b["versioning"]), ("access logging", b["access_logging"])) if not ok]
        if missing:
            out.append({"resource": rid, "evidence": {"missing_controls": missing, "district": b["district"]}})
    return out


def rds_student_data(s: State) -> list[dict]:
    out = []
    for rid, d in _of(s, "aws_db_instance"):
        if d["data_class"] != "student-pii":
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


def iam_cross_district(s: State) -> list[dict]:
    out = []
    bucket_district = {rid: b["district"] for rid, b in _of(s, "aws_s3_bucket") if b["district"]}
    for rid, r in _of(s, "aws_iam_role"):
        for st in r["statements"]:
            if st["effect"] != "Allow" or st["district_tag_condition"]:
                continue
            reach = sorted({bucket_district[x] for x in st["resources"] if x in bucket_district})
            allowed = {r["district"]} if r["district"] else set()
            if len(reach) > 1 or (reach and set(reach) - allowed):
                out.append({"resource": rid, "evidence": {"districts_reachable": reach, "own_district": r["district"] or "none", "tag_condition": False}})
                break
    return out


def trail_coverage(s: State) -> list[dict]:
    out = []
    for rid, t in _of(s, "aws_cloudtrail"):
        bad = [n for n, fail in (("single region", not t["multi_region"]), ("no log file validation", not t["log_validation"])) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad}})
    return out


def kms_rotation(s: State) -> list[dict]:
    return [{"resource": rid, "evidence": {"purpose": k["purpose"], "rotation": False}} for rid, k in _of(s, "aws_kms_key") if not k["rotation"]]


def llm_prompt_logs(s: State) -> list[dict]:
    out = []
    for rid, g in _of(s, "aws_cloudwatch_log_group"):
        if g["contains"] != "prompts":
            continue
        bad = [n for n, fail in (("no retention limit" if g["retention_days"] == 0 else f"retention over {MAX_PROMPT_RETENTION_DAYS} days", g["retention_days"] == 0 or g["retention_days"] > MAX_PROMPT_RETENTION_DAYS),
                                 ("no customer key", not g["kms_key"]), ("no PII redaction", not g["redaction"])) if fail]
        if bad:
            out.append({"resource": rid, "evidence": {"problems": bad, "retention_days": g["retention_days"]}})
    return out


def llm_injection_guard(s: State) -> list[dict]:
    return [{"resource": rid, "evidence": {"guardrail": f["guardrail"], "ingests": f["ingests"], "tools": len(f["tools"])}}
            for rid, f in _of(s, "aws_lambda_function") if f["ingests"] == "student-authored-text" and f["guardrail"] != "block"]


RULES: dict[str, Rule] = {r.id: r for r in (
    Rule("s3-public-exposure", "Bucket without a public access block and not an approved public site", "critical", ("FERPA", "SOC2 CC6.1"), s3_public_exposure),
    Rule("sg-open-ingress", "Security group open to the world on a non-public port", "critical", ("SOC2 CC6.6",), sg_open_ingress),
    Rule("iam-cross-district", "Role can read another district's student data without a district condition", "critical", ("FERPA", "SOC2 CC6.3"), iam_cross_district),
    Rule("iam-wildcard", "Role with a wildcard allow that is not a MFA-protected break-glass role", "high", ("SOC2 CC6.3",), iam_wildcard),
    Rule("s3-student-encryption", "Student-data bucket not encrypted with a customer-managed key", "high", ("FERPA", "SOC2 CC6.7"), s3_student_encryption),
    Rule("rds-student-data", "Student-data database unencrypted, public or thinly backed up", "high", ("FERPA", "SOC2 A1.2"), rds_student_data),
    Rule("cloudtrail-coverage", "Audit trail not multi-region or without log file validation", "high", ("SOC2 CC7.2",), trail_coverage),
    Rule("llm-prompt-logs", "Assistant prompt logs kept too long, unencrypted or not redacted", "high", ("COPPA", "FERPA"), llm_prompt_logs),
    Rule("llm-injection-guard", "Assistant reads student-written text without a blocking injection guardrail", "high", ("COPPA", "FERPA"), llm_injection_guard),
    Rule("s3-hygiene", "Student-data bucket without versioning or access logging", "medium", ("SOC2 CC7.2",), s3_hygiene),
    Rule("kms-rotation", "Customer key without annual rotation", "medium", ("SOC2 CC6.7",), kms_rotation),
)}
ORDER = {"critical": 0, "high": 1, "medium": 2}


def evaluate(s: State) -> list[dict]:
    out = []
    for rule in RULES.values():
        for f in rule.check(s):
            out.append({"id": f"{rule.id}:{f['resource']}", "rule": rule.id, "severity": rule.severity, "title": rule.title, "controls": list(rule.controls), **f})
    return sorted(out, key=lambda f: (ORDER[f["severity"]], f["id"]))
