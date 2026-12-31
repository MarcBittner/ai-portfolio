"""Compares the three environments and writes the verdict, the rollback steps and the change note."""

from __future__ import annotations

import re

from parity.inputs import InputError, parse

ENVS = ("dev", "prestaging", "prod")
NAMES = {"dev": "dev", "prestaging": "pre-staging", "prod": "prod"}
SECRET = re.compile(r"password|passwd|secret|token|api_?key|private_?key", re.I)
REFERENCE = re.compile(r"^(arn:aws:(secretsmanager|ssm):|/)")
MUST_MATCH = re.compile(r"(^|[._])(runtime|node_version|engine|engine_version|kubernetes_version|cluster_version|container_port|health_check_path)$")
SIZE = re.compile(r"(^|[._])(cpu|memory|desired_count|replicas|min_capacity|max_capacity|instance_class|instance_type)$")
EXPECTED = re.compile(r"(^|[._])(environment|env|name|domain|bucket|vpc_id|subnet_ids|log_level|account_id|role_arn)$|_arn$|_url$|(?i:_queue)$")
RANK = {"block": 0, "review": 1, "expected": 2}
SIZES = {"nano": 1, "micro": 2, "small": 3, "medium": 4, "large": 5, "xlarge": 6}


def _number(value: str | None) -> float | None:
    if value is None:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", value):
        return float(value)
    m = re.fullmatch(r"(?:db\.)?[a-z0-9-]+\.(\d*)(nano|micro|small|medium|large|xlarge)", value)
    return SIZES[m[2]] + int(m[1] or 0) / 100 if m else None


def _hidden(key: str, value: str | None) -> str | None:
    if value is None or not SECRET.search(key) or REFERENCE.match(value):
        return value
    return "(value hidden)"


def _judge(key: str, pre: str | None, prod: str | None) -> tuple[str, str] | None:
    """Level and reason for one setting, or None when there is nothing to say."""
    if SECRET.search(key) and any(v is not None and not REFERENCE.match(v) for v in (pre, prod)):
        return "block", "A secret is written into the inputs. Keep it in Secrets Manager or Parameter Store and pass the ARN."
    if key == "multi_az" and prod != "true":
        return "block", "Prod runs in one availability zone."
    if key == "deletion_protection" and prod != "true":
        return "block", "The prod database can be deleted by one apply."
    if key == "publicly_accessible" and prod == "true":
        return "block", "The prod database can be reached from the internet."
    if key == "backup_retention_days" and (_number(prod) or 0) < 7:
        return "block", "Prod keeps backups for less than 7 days."
    if pre == prod:
        return None
    if key == "image_tag":
        return "expected", "This is the release: prod moves to the image running in pre-staging."
    if key.startswith("feature_flags."):
        if prod is None:
            return "block", "The flag exists in pre-staging and not in prod, so the new code meets an unset flag."
        return "review", "The flag is set differently, so prod would run a path pre-staging did not test."
    if pre is None or prod is None:
        return "block" if key.startswith("env_vars.") else "review", f"Set in {'prod' if pre is None else 'pre-staging'} only."
    if SECRET.search(key):
        return "expected", "Each environment points to its own secret."
    if MUST_MATCH.search(key):
        return "block", "Prod would run something pre-staging did not test."
    if SIZE.search(key):
        a, b = _number(pre), _number(prod)
        if a is not None and b is not None and b < a:
            return "review", "Prod is smaller than pre-staging."
        return "expected", "Sizes may differ between environments."
    if EXPECTED.search(key):
        return "expected", "Names and addresses differ by design."
    return "review", "Differs, and no rule says it should."


def check(texts: dict, platform: str = "ecs", migration: str = "none") -> dict:
    if platform not in ("ecs", "eks"):
        raise InputError("platform: expected ecs or eks")
    if migration not in ("none", "additive", "destructive"):
        raise InputError("migration: expected none, additive or destructive")
    for env in ENVS:
        if not isinstance(texts.get(env), str):
            raise InputError(f"{NAMES[env]}: expected the inputs as text")
    cfg = {env: parse(texts[env], NAMES[env]) for env in ENVS}
    pre, prod = cfg["prestaging"], cfg["prod"]
    for env in ("prestaging", "prod"):
        if not cfg[env].get("image_tag"):
            raise InputError(f"{NAMES[env]}: image_tag is missing, so there is no release to compare")

    findings = []
    safety = ["multi_az", "deletion_protection", "backup_retention_days"]
    for key in sorted(set(pre) | set(prod) | set(safety)):
        judged = _judge(key, pre.get(key), prod.get(key))
        if judged:
            findings.append({"key": key, "level": judged[0], "why": judged[1], **{e: _hidden(key, cfg[e].get(key)) for e in ENVS}})
    if migration == "destructive":
        findings.append({"key": "database migration", "level": "block", "why": "It drops or renames data, so the old image does not undo it. Add first, remove in a later release.",
                         "dev": None, "prestaging": "destructive", "prod": None})
    findings.sort(key=lambda f: (RANK[f["level"]], f["key"]))

    counts = {level: sum(f["level"] == level for f in findings) for level in RANK}
    new, old = pre["image_tag"], prod["image_tag"]
    if counts["block"]:
        verdict, headline = "block", f"Do not promote: {counts['block']} to fix first"
    elif counts["review"]:
        verdict, headline = "review", f"Can promote after a second look at {counts['review']}"
    else:
        verdict, headline = "ready", f"Ready to promote {new} to prod"
    return {"verdict": verdict, "headline": headline, "release": {"from": old, "to": new}, "counts": counts, "findings": findings,
            "rollback": rollback(platform, migration, old, new, prod), "note": note(headline, platform, migration, old, new, findings)}


def rollback(platform: str, migration: str, old: str, new: str, prod: dict) -> list[str]:
    flags = sorted(k.removeprefix("feature_flags.") for k, v in prod.items() if k.startswith("feature_flags.") and v == "true")
    steps = [f"Turn off the newest feature flags first. On in prod today: {', '.join(flags) or 'none'}."]
    if migration == "destructive":
        steps.append("Restore the database to a point just before the migration. Writes made after it are lost.")
    if platform == "ecs":
        steps += [f"Find the last task definition revision that ran {old}: aws ecs list-task-definitions --family-prefix SERVICE --sort DESC",
                  "aws ecs update-service --cluster prod --service SERVICE --task-definition SERVICE:REVISION",
                  "aws ecs wait services-stable --cluster prod --services SERVICE"]
    else:
        steps += [f"git revert the commit that moved image_tag from {old} to {new}, and merge it.",
                  "argocd app sync SERVICE-prod", "argocd app wait SERVICE-prod --health"]
    steps.append("Open the health check and watch error rate and latency for 15 minutes.")
    return steps


def note(headline: str, platform: str, migration: str, old: str, new: str, findings: list[dict]) -> str:
    lines = [f"Change: promote {old} -> {new} to prod ({platform.upper()})", f"Database migration: {migration}", f"Result: {headline}"]
    lines += [f"- {f['level']}: {f['key']}: {f['why']}" for f in findings if f["level"] != "expected"]
    lines += [f"Rollback target: {old}", "Approver:", "Date:"]
    return "\n".join(lines)
