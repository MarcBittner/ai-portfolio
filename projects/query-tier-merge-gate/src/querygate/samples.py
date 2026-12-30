"""Made-up plans for a made-up scene search service."""
import json


def _rc(address, after, actions=("update",)):
    return {"address": address, "type": address.split(".")[0], "change": {"actions": list(actions), "after": after}}


def build(broad=False, ceiling=24, pool=10, alarms=True, secret=False, replace_db=False, open_port=False):
    action = "s3:*" if broad else "s3:GetObject"
    resource = "*" if broad else "arn:aws:s3:::example-scenes/*"
    env = [{"name": "QUERY_CONCURRENCY", "value": "8"}, {"name": "DB_POOL_SIZE", "value": str(pool)}]
    if secret:
        env.append({"name": "DB_PASSWORD", "value": "example-not-real"})
    changes = [
        _rc("aws_iam_role_policy.search_task", {"policy": json.dumps({"Statement": [{"Effect": "Allow", "Action": [action], "Resource": [resource]}]})}),
        _rc("aws_s3_bucket_public_access_block.scenes", {k: True for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")}),
        _rc("aws_vpc_security_group_ingress_rule.search", {"from_port": 5432 if open_port else 443, "to_port": 5432 if open_port else 443, "cidr_ipv4": "0.0.0.0/0"}),
        _rc("aws_ecs_task_definition.search", {"family": "scene-search", "container_definitions": json.dumps([{"name": "api", "environment": env}])}, ("delete", "create")),
        _rc("aws_ecs_service.search", {"name": "scene-search", "desired_count": 4}),
        _rc("aws_appautoscaling_target.search", {"resource_id": "service/example/scene-search", "max_capacity": ceiling}),
        _rc("aws_api_gateway_method_settings.search", {"settings": [{"throttling_rate_limit": 200}]}),
        _rc("aws_db_instance.catalog", {"identifier": "scene-catalog"}, ("delete", "create") if replace_db else ("update",)),
    ]
    if alarms:
        for i, (key, value) in enumerate((("ServiceName", "scene-search"), ("DBInstanceIdentifier", "scene-catalog"))):
            changes.append(_rc(f"aws_cloudwatch_metric_alarm.a{i}", {"dimensions": {key: value}, "alarm_actions": ["arn:aws:sns:us-east-1:111111111111:on-call"]}))
    return {"format_version": "1.2", "resource_changes": changes}


SAMPLES = {
    "rush": {"title": "Quick fix before the launch", "note": "Widens the task role, opens the database port to debug, and puts the password in the task.", "args": {"broad": True, "open_port": True, "secret": True, "ceiling": 8, "alarms": False}},
    "scale": {"title": "Bigger pool, more throughput", "note": "Raises the connection pool and replaces the catalog database.", "args": {"pool": 25, "replace_db": True, "ceiling": 24}},
    "paved": {"title": "The paved road", "note": "Narrow role, room for the peak, alarms wired to on-call.", "args": {}},
}
