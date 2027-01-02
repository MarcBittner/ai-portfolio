"""One press of the button: every service under one rule, and one service opened."""
from functools import lru_cache

from golive import compare, engine, words

ORDER = {"stopped": 0, "unknown": 1, "fine": 2}
EVIDENCE = {
    "aws_s3_bucket": ("bucket",),
    "aws_s3_bucket_public_access_block": ("restrict_public_buckets", "ignore_public_acls"),
    "aws_s3_bucket_policy": ("policy",),
    "google_storage_bucket": ("public_access_prevention",),
    "google_storage_bucket_iam_member": ("member",),
    "aws_db_instance": ("backup_retention_period", "delete_automated_backups", "deletion_protection"),
    "google_sql_database_instance": (
        "database_version", "settings[0].backup_configuration[0].point_in_time_recovery_enabled",
        "settings[0].backup_configuration[0].binary_log_enabled",
        "settings[0].backup_configuration[0].transaction_log_retention_days",
        "settings[0].deletion_protection_enabled", "settings[0].retain_backups_on_delete",
    ),
    "aws_iam_role": ("assume_role_policy",),
    "google_iam_workload_identity_pool_provider": ("attribute_condition",),
    "google_service_account_iam_member": ("member",),
}
KINDS = {1: ("_s3_bucket", "_storage_bucket"), 2: ("_db_instance", "_sql_database"),
         3: ("_iam_role", "workload_identity", "service_account_iam")}


def case(rule, service, folder="."):
    return {**engine.with_plan(service, folder), "rule": rule}


def sentence(counts, total):
    stopped, fine, unknown = counts["stopped"], counts["fine"], counts["unknown"]
    return (f"Live today, this rule stops {stopped} of {total} releases. {fine} {'is' if fine == 1 else 'are'} fine. "
            f"{unknown} cannot be judged from {'its plan' if unknown == 1 else 'their plans'}.")


def test(rule):
    services = engine.services()
    results = engine.judge(rule, [case(rule, s) for s in services])
    rows = [{"id": s["id"], "name": s["name"], "team": s["team"], "cloud": engine.CLOUDS[s["cloud"]],
             "verdict": results[s["id"]]["verdict"], "reason": words.row_reason(rule, s, results[s["id"]])}
            for s in services]
    rows.sort(key=lambda r: ORDER[r["verdict"]])
    counts = {v: sum(r["verdict"] == v for r in rows) for v in ORDER}
    return {"rule": rule, "counts": counts, "sentence": sentence(counts, len(rows)), "rows": rows, "check": check()}


@lru_cache(maxsize=1)
def check():
    """The rules against the answers written first, and against the exam plans. Same program, one run."""
    written = engine.answers()
    cases = [{**case(rule, s), "id": f"{rule}:{s['id']}"} for s in engine.services() for rule in engine.RULES]
    got = engine.judge(0, cases)
    right = sum(got[f"{rule}:{sid}"]["verdict"] == expected for (sid, rule), expected in written.items())
    exam = engine.exam()
    graded = engine.judge(0, exam) if exam else {}
    pairs = [(graded[c["id"]]["verdict"], c["expected"]) for c in exam]
    score = {
        "total": len(pairs),
        "right": sum(a == b for a, b in pairs),
        "wrong_fine": sum(a != b and a == "fine" for a, b in pairs),
        "wrong_stopped": sum(a != b and a == "stopped" for a, b in pairs),
        "left": sum(a != b and a == "unknown" for a, b in pairs),
    }
    score["wrong"] = score["wrong_fine"] + score["wrong_stopped"]
    return {"written": len(written), "written_right": right, "exam": score}


def evidence(rule, plan):
    lines = []
    for address, values in sorted(compare.resources(plan).items()):
        kind = next((k for k in EVIDENCE if address.split(".")[-2].split("[")[0] == k), None)
        if not kind or not any(part in kind for part in KINDS[rule]):
            continue
        lines += [{"address": address, "attribute": a.replace("[0]", ""), "value": compare.short(values.get(a, "not set"))}
                  for a in EVIDENCE[kind] if a in values or kind == "google_sql_database_instance"]
    return lines


def account_record(service):
    key = "restrict_public_buckets" if service["cloud"] == "aws" else "public_access_prevention_enforced"
    value = (service["account"] or {}).get(key)
    return [{"address": "account record (typed in, not in the plan)", "attribute": key,
             "value": "not on record" if value is None else str(value).lower()}]


def row(rule, service_id):
    service = next((s for s in engine.services() if s["id"] == service_id), None)
    if service is None:
        return None
    before = case(rule, service)
    result = engine.judge(rule, [before])[service_id]
    folder = f"fix{rule}"
    out = {
        "id": service_id, "name": service["name"], "team": service["team"], "cloud": engine.CLOUDS[service["cloud"]],
        "promise": engine.RULES[rule], "needs": words.NEEDS[rule, service["cloud"]], "verdict": result["verdict"],
        "reason": words.row_reason(rule, service, result), "not_read": result["not_read"],
        "deciding": result["findings"], "evidence": [], "fix": None, "note": None,
    }
    if result["verdict"] == "fine":
        out["evidence"] = evidence(rule, before["plan"])
        if rule == 1 and not result["none"]:
            out["evidence"] += account_record(service)
        return out
    after = case(rule, service, folder)
    if after["plan"] is None:
        return out
    second = engine.judge(rule, [after])[service_id]
    files = compare.terraform_diff(service_id, folder)
    changed = compare.plan_lines(before["plan"], after["plan"])
    out["fix"] = {"files": files, "lines": changed, "verdict": second["verdict"]}
    if second["verdict"] == "fine":
        out["note"] = words.note(rule, service, result, [f["file"] for f in files])
    return out
