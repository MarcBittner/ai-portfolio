"""Checks over `terraform show -json` output for an ECS query service."""
import argparse
import json
import math
import sys

STATEFUL = {"aws_db_instance", "aws_rds_cluster", "aws_s3_bucket", "aws_efs_file_system", "aws_dynamodb_table"}
SECRET_WORDS = ("PASSWORD", "SECRET", "TOKEN", "API_KEY", "PRIVATE_KEY")
HEADROOM = 1.25


class BadPlan(ValueError):
    pass


def _list(value):
    return value if isinstance(value, list) else [value]


def _json(text, address, field):
    try:
        return json.loads(text)
    except (TypeError, ValueError) as exc:
        raise BadPlan(f"{address}: {field} is not valid JSON") from exc


def _resources(plan):
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list) or not changes:
        raise BadPlan("resource_changes: not found; paste the output of `terraform show -json tfplan`")
    out = []
    for i, c in enumerate(changes):
        try:
            change = c["change"]
            out.append((str(c["address"]), str(c["type"]), list(change["actions"]), dict(change.get("after") or {})))
        except (KeyError, TypeError, ValueError) as exc:
            raise BadPlan(f"resource_changes[{i}]: needs address, type and change.actions") from exc
    return out


def _containers(after, address):
    return _json(after.get("container_definitions"), address, "container_definitions")


def review(plan, peak=60.0, seconds=1.5, db_limit=400):
    findings = []

    def add(level, area, address, problem, fix):
        findings.append({"level": level, "area": area, "address": address, "problem": problem, "fix": fix})

    try:
        resources = _resources(plan)
        services, tasks, ceilings, alarms, capacity = [], {}, {}, set(), []
        for address, kind, actions, after in resources:
            if kind in STATEFUL and "delete" in actions:
                verb = "replaced" if "create" in actions else "destroyed"
                add("block", "Data safety", address, f"This stored data would be {verb}.", "lifecycle { prevent_destroy = true }  # and migrate the data before changing this")
            if actions == ["delete"]:
                continue
            if kind in ("aws_iam_policy", "aws_iam_role_policy"):
                for s in _list(_json(after.get("policy"), address, "policy").get("Statement", [])):
                    if s.get("Effect") != "Allow":
                        continue
                    wide = [a for a in _list(s.get("Action", [])) if a == "*" or a.endswith(":*")]
                    if wide or "NotAction" in s:
                        where = "on every resource" if "*" in _list(s.get("Resource", [])) else "on its resources"
                        add("block", "Least privilege", address, f"Allows {', '.join(wide) or 'everything except a list'} {where}.", 'Action = ["s3:GetObject"]\nResource = ["${aws_s3_bucket.scenes.arn}/*"]')
            elif kind == "aws_s3_bucket_public_access_block":
                off = [k for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets") if after.get(k) is not True]
                if off:
                    add("block", "Exposure", address, f"The bucket can be made public: {', '.join(off)} not on.", "\n".join(f"{k} = true" for k in off))
            elif kind in ("aws_vpc_security_group_ingress_rule", "aws_security_group_rule", "aws_security_group"):
                if kind == "aws_security_group":
                    rules = after.get("ingress") or []
                else:
                    rules = [after] if after.get("type", "ingress") == "ingress" else []
                for r in rules:
                    cidrs = [r.get("cidr_ipv4"), r.get("cidr_ipv6"), *(r.get("cidr_blocks") or []), *(r.get("ipv6_cidr_blocks") or [])]
                    if ("0.0.0.0/0" in cidrs or "::/0" in cidrs) and not (r.get("from_port") == r.get("to_port") == 443):
                        add("block", "Exposure", address, f"Open to the whole internet on port {r.get('from_port', 'any')}.", "referenced_security_group_id = aws_security_group.load_balancer.id")
            elif kind == "aws_ecs_task_definition":
                env = {}
                for c in _containers(after, address):
                    for e in c.get("environment") or []:
                        env[str(e.get("name"))] = str(e.get("value"))
                for name in env:
                    if any(w in name.upper() for w in SECRET_WORDS):
                        add("block", "Secrets", address, f"{name} is written as plain text in the task definition.", f'secrets = [{{ name = "{name}", valueFrom = aws_secretsmanager_secret.{name.lower()}.arn }}]')
                tasks[after.get("family")] = env
            elif kind == "aws_ecs_service":
                services.append((address, after))
            elif kind == "aws_appautoscaling_target":
                ceilings[str(after.get("resource_id", "")).rsplit("/", 1)[-1]] = after.get("max_capacity")
            elif kind == "aws_cloudwatch_metric_alarm" and after.get("alarm_actions"):
                alarms.update((after.get("dimensions") or {}).values())
            elif kind == "aws_api_gateway_method_settings":
                for s in after.get("settings") or []:
                    rate = s.get("throttling_rate_limit")
                    if rate is not None and 0 <= rate < peak:
                        add("block", "Capacity", address, f"The API throttles at {rate:g} requests a second; the expected peak is {peak:g}.", f"throttling_rate_limit = {math.ceil(peak * HEADROOM)}")

        connections = 0
        for address, after in services:
            name = after.get("name")
            env = tasks.get(name, {})
            top = ceilings.get(name) or after.get("desired_count") or 0
            connections += int(top) * int(env.get("DB_POOL_SIZE", 0))
            if "QUERY_CONCURRENCY" in env:
                each = int(env["QUERY_CONCURRENCY"])
                if each < 1:
                    raise BadPlan(f"{address}: QUERY_CONCURRENCY must be 1 or more")
                need = math.ceil(peak * seconds / each)
                capacity.append({"service": name, "needed_tasks": need, "max_tasks": int(top), "in_flight": math.ceil(peak * seconds), "serves_per_second": round(int(top) * each / seconds, 1)})
                if top < need:
                    add("block", "Capacity", address, f"At peak {need} tasks are needed and it can reach {top}: searches would queue.", f"max_capacity = {math.ceil(need * HEADROOM)}")
                elif top < need * HEADROOM:
                    add("warn", "Capacity", address, f"At peak it needs {need} of its {top} tasks; a lost zone or a burst leaves no room.", f"max_capacity = {math.ceil(need * HEADROOM)}")
        for address, kind, actions, after in resources:
            if actions == ["delete"]:
                continue
            if kind == "aws_ecs_service" and after.get("name") not in alarms:
                add("warn", "Observability", address, "No alarm with an action watches this service.", f'dimensions = {{ ServiceName = "{after.get("name")}" }}\nalarm_actions = [aws_sns_topic.on_call.arn]')
            if kind == "aws_db_instance":
                if after.get("identifier") not in alarms:
                    add("warn", "Observability", address, "No alarm with an action watches this database.", f'dimensions = {{ DBInstanceIdentifier = "{after.get("identifier")}" }}\nalarm_actions = [aws_sns_topic.on_call.arn]')
                if connections > db_limit:
                    add("block", "Capacity", address, f"At full scale the services open {connections} connections; the database accepts {db_limit}.", "Put RDS Proxy in front, or lower DB_POOL_SIZE")
    except BadPlan:
        raise
    except (TypeError, ValueError, AttributeError, OverflowError) as exc:
        raise BadPlan(f"the plan has a value of an unexpected kind: {exc}") from exc

    blocks = sum(f["level"] == "block" for f in findings)
    findings.sort(key=lambda f: f["level"] != "block")
    verdict = "blocked" if blocks else "warnings" if findings else "pass"
    return {"verdict": verdict, "blocking": blocks, "warnings": len(findings) - blocks, "findings": findings, "capacity": capacity, "connections": connections, "db_limit": db_limit, "resources": len(resources)}


def comment(result):
    head = {"blocked": "Merge blocked", "warnings": "Can merge, with warnings", "pass": "Passed"}[result["verdict"]]
    lines = [f"**Query tier gate: {head}** ({result['blocking']} blocking, {result['warnings']} warnings, {result['resources']} resources)"]
    lines += [f"- [{f['level']}] {f['area']}, `{f['address']}`: {f['problem']}" for f in result["findings"]]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fail a pipeline on a Terraform plan that should not merge.")
    ap.add_argument("plan")
    ap.add_argument("--peak", type=float, default=60.0, help="searches per second at peak")
    ap.add_argument("--seconds", type=float, default=1.5, help="time one search takes")
    ap.add_argument("--db-limit", type=int, default=400, help="connections the database accepts")
    a = ap.parse_args(argv)
    try:
        with open(a.plan) as fh:
            result = review(json.load(fh), a.peak, a.seconds, a.db_limit)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"could not read the plan: {exc}", file=sys.stderr)
        return 2
    print(comment(result))
    return 1 if result["verdict"] == "blocked" else 0


if __name__ == "__main__":
    sys.exit(main())
