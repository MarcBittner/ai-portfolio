"""Deterministic checks: Terraform plan review, read-only AWS CLI generation, RCA correlation, DR scoring."""

from __future__ import annotations

from desk.fixtures import DR_DRILLS, INCIDENTS, PLANS, RPO_MIN, RTO_MIN

STATEFUL = {"aws_connect_instance", "aws_connect_phone_number", "aws_connect_contact_flow", "aws_connect_queue", "aws_s3_bucket", "aws_kms_key"}
CLI = {
    "aws_connect_instance": "aws connect describe-instance --instance-id $INSTANCE_ID",
    "aws_connect_phone_number": "aws connect list-phone-numbers-v2 --target-arn $INSTANCE_ARN",
    "aws_connect_contact_flow": "aws connect list-contact-flows --instance-id $INSTANCE_ID --contact-flow-types CONTACT_FLOW",
    "aws_connect_queue": "aws connect list-queues --instance-id $INSTANCE_ID",
    "aws_s3_bucket": "aws s3api get-bucket-versioning --bucket $RECORDINGS_BUCKET",
    "aws_kms_key": "aws kms get-key-rotation-status --key-id $KEY_ID",
    "aws_lambda_function": "aws lambda get-function-configuration --function-name $FUNCTION",
    "aws_security_group_rule": "aws ec2 describe-security-group-rules --filters Name=group-id,Values=$SG_ID",
}


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def review_plan(pid: str) -> dict:
    plan = PLANS[pid]
    findings, checks = [], []
    for rc in plan["resource_changes"]:
        acts, t, addr = rc["actions"], rc["type"], rc["address"]
        before, after = rc.get("before", {}), rc.get("after", {})
        replace = "delete" in acts and "create" in acts
        if replace and t in STATEFUL:
            sev = "block" if t in {"aws_connect_instance", "aws_connect_phone_number"} else "review"
            findings.append({"address": addr, "severity": sev, "rule": "replace-stateful", "why": f"{t} is destroyed and recreated; Connect instance, number and flow identifiers change and live calls drop. Use an in-place update or `moved`/import."})
        if t == "aws_s3_bucket" and before.get("versioning") and not after.get("versioning"):
            findings.append({"address": addr, "severity": "block", "rule": "recordings-versioning-off", "why": "Turning versioning off on the recordings bucket removes the rollback path for deleted or overwritten call recordings."})
        if t == "aws_kms_key" and before.get("enable_key_rotation") and not after.get("enable_key_rotation"):
            findings.append({"address": addr, "severity": "block", "rule": "kms-rotation-off", "why": "Key rotation disabled on the key that encrypts recordings; fails the production readiness list."})
        if t == "aws_security_group_rule" and "0.0.0.0/0" in after.get("cidr_blocks", []):
            findings.append({"address": addr, "severity": "block", "rule": "open-ingress", "why": "Ingress open to the internet on an agent-facing port; restrict to the corporate or VPN range."})
        if t in CLI:
            checks.append({"address": addr, "command": CLI[t]})
    verdict = "block" if any(f["severity"] == "block" for f in findings) else ("review" if findings else "apply")
    return {"id": pid, "title": plan["title"], "changes": plan["resource_changes"], "findings": findings, "cli_checks": checks, "verdict": verdict,
            "next": {"apply": "Safe to apply after the standard approval.", "review": "Needs a named reviewer before apply.", "block": "Do not apply. Revise the plan; the checks above are the read-only evidence to attach."}[verdict]}


def rca(iid: str) -> dict:
    inc = INCIDENTS[iid]
    onset = minutes(inc["onset"])
    series = inc["metrics"]
    baseline = sum(v for _, v in series if minutes(_) < onset) / max(1, sum(1 for t, _ in series if minutes(t) < onset))
    low = min(v for _, v in series)
    drop = round(100 * (baseline - low) / baseline) if baseline else 0
    material = drop >= 20
    suspects = []
    if material:
        for ts, name, who, detail in inc["events"]:
            gap = onset - minutes(ts)
            if 0 <= gap <= 15:
                suspects.append({"time": ts, "event": name, "actor": who, "detail": detail, "minutes_before_onset": gap})
    cause = suspects[0] if suspects else None
    if len(suspects) > 1:
        cause = max(suspects, key=lambda s: ("Concurrency" in s["detail"] or "concurrency" in s["detail"], -s["minutes_before_onset"]))
    mttr = minutes(inc["recovery"][0]) - onset if inc["recovery"] else None
    if not material:
        statement = "No material drop (under 20 percent). Not an incident; the unrelated change is not a suspect."
    elif cause:
        statement = f"{cause['event']} by {cause['actor']} at {cause['time']} ({cause['detail']}) is the most likely cause; {drop}% drop from a baseline of {baseline:.0f}."
    else:
        statement = "Material drop with no change in the 15 minutes before onset; widen the search to dependencies."
    actions = []
    if cause:
        actions = ["Add a pre-publish check: a contact flow that calls a Lambda must verify the function's reserved concurrency is above zero.", "Alarm on ContactsHandled falling below 50% of the 1-hour baseline for 2 datapoints.", "Roll back by restoring the previous flow version (aws connect describe-contact-flow --contact-flow-id)."]
    return {"id": iid, "title": inc["title"], "metric": inc["metric"], "series": series, "baseline": round(baseline), "drop_percent": drop, "material": material,
            "suspects": suspects, "cause": cause, "mttr_minutes": mttr, "statement": statement, "actions": actions,
            "timeline": sorted([(ts, name, detail) for ts, name, _w, detail in inc["events"]] + [(inc["onset"], "ONSET", f"{inc['metric']} falls")])}


def dr(did: str) -> dict:
    d = DR_DRILLS[did]
    rto = minutes(d["healthy"]) - minutes(d["outage"])
    rpo = minutes(d["outage"]) - minutes(d["last_backup"])
    checks = [("RTO", rto, RTO_MIN, rto <= RTO_MIN), ("RPO", rpo, RPO_MIN, rpo <= RPO_MIN), ("Restored data validated", d["data_validated"], True, d["data_validated"])]
    passed = all(c[3] for c in checks)
    follow = []
    if rto > RTO_MIN:
        follow.append("Pre-provision the standby Connect instance and Lambda aliases; restore start lagged the outage by %d minutes." % (minutes(d["restore_start"]) - minutes(d["outage"])))
    if rpo > RPO_MIN:
        follow.append("Shorten the replication or backup interval to under %d minutes." % RPO_MIN)
    if not d["data_validated"]:
        follow.append("A drill without a data check does not count: validate queues, flows and recordings before closing it.")
    return {"id": did, "title": d["title"], "rto_minutes": rto, "rpo_minutes": rpo, "targets": {"rto": RTO_MIN, "rpo": RPO_MIN},
            "checks": [{"name": n, "value": v, "target": t, "ok": ok} for n, v, t, ok in checks], "verdict": "pass" if passed else "fail", "follow_ups": follow}
