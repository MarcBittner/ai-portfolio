"""The alarms, log groups and dashboard for what a template runs, added to that same template."""

import copy
import json

from .model import of_type, props, refers_to, resources

TOPIC = "OpsAlertTopic"
DASHBOARD = "OpsDashboard"
RETENTION_DAYS = 90

# type -> (namespace, [(metric, statistic, comparison, threshold, periods)])
ALARMS = {
    "AWS::RDS::DBInstance": ("AWS/RDS", [
        ("CPUUtilization", "Average", ">", 80, 3),
        ("FreeStorageSpace", "Minimum", "<", 10 * 1024**3, 1),
    ]),
    "AWS::ElasticLoadBalancingV2::LoadBalancer": ("AWS/ApplicationELB", [
        ("HTTPCode_Target_5XX_Count", "Sum", ">", 10, 2),
        ("TargetResponseTime", "Average", ">", 1, 3),
    ]),
    "AWS::Lambda::Function": ("AWS/Lambda", [
        ("Errors", "Sum", ">", 0, 1),
        ("Throttles", "Sum", ">", 0, 1),
    ]),
    "AWS::ECS::Service": ("AWS/ECS", [
        ("CPUUtilization", "Average", ">", 80, 3),
        ("MemoryUtilization", "Average", ">", 80, 3),
    ]),
    "AWS::EC2::Instance": ("AWS/EC2", [
        ("StatusCheckFailed", "Maximum", ">", 0, 2),
        ("CPUUtilization", "Average", ">", 80, 3),
    ]),
    "AWS::SQS::Queue": ("AWS/SQS", [("ApproximateAgeOfOldestMessage", "Maximum", ">", 900, 1)]),
}
OPERATORS = {">": "GreaterThanThreshold", "<": "LessThanThreshold"}


def dimensions(template, name, resource):
    """(dimension name, CloudFormation value, the same as a Fn::Sub placeholder) per dimension."""
    kind = resource["Type"]
    ref = ({"Ref": name}, "${" + name + "}")

    def att(attr):
        return {"Fn::GetAtt": [name, attr]}, "${" + name + "." + attr + "}"

    if kind == "AWS::RDS::DBInstance":
        return [("DBInstanceIdentifier", *ref)]
    if kind == "AWS::ElasticLoadBalancingV2::LoadBalancer":
        return [("LoadBalancer", *att("LoadBalancerFullName"))]
    if kind == "AWS::Lambda::Function":
        return [("FunctionName", *ref)]
    if kind == "AWS::EC2::Instance":
        return [("InstanceId", *ref)]
    if kind == "AWS::SQS::Queue":
        return [("QueueName", *att("QueueName"))]
    cluster = props(resource).get("Cluster", "default")
    target = cluster.get("Ref") if isinstance(cluster, dict) else None
    if target in resources(template):
        placeholder = "${" + target + "}"
    else:
        cluster = cluster if isinstance(cluster, str) else "default"
        placeholder = cluster.split("/")[-1]
        cluster = placeholder
    return [("ClusterName", cluster, placeholder), ("ServiceName", *att("Name"))]


def unwatched(template):
    alarms = [r for _, r in of_type(template, "AWS::CloudWatch::Alarm")]
    return [n for n, r in resources(template).items()
            if r["Type"] in ALARMS and not any(refers_to(props(a).get("Dimensions"), n) for a in alarms)]


def functions_without_retention(template):
    groups = [props(r) for _, r in of_type(template, "AWS::Logs::LogGroup")]
    return [n for n, _ in of_type(template, "AWS::Lambda::Function")
            if not any(g.get("RetentionInDays") and refers_to(g.get("LogGroupName"), n) for g in groups)]


def add_monitoring(template):
    """Returns (new template, names of the resources added)."""
    out = copy.deepcopy(template)
    res = out["Resources"]
    added = []

    def put(base, resource):
        name, i = base, 2
        while name in res:
            name, i = f"{base}{i}", i + 1
        res[name] = resource
        added.append(name)
        return name

    targets = unwatched(template)
    widgets = []
    if targets:
        topic = TOPIC if res.get(TOPIC, {}).get("Type") == "AWS::SNS::Topic" else put(
            TOPIC, {"Type": "AWS::SNS::Topic", "Properties": {"KmsMasterKeyId": "alias/aws/sns"}})
    for target in targets:
        resource = resources(template)[target]
        namespace, rules = ALARMS[resource["Type"]]
        dims = dimensions(template, target, resource)
        for metric, statistic, op, threshold, periods in rules:
            put(f"{target}{metric.replace('_', '')}Alarm", {"Type": "AWS::CloudWatch::Alarm", "Properties": {
                "AlarmDescription": f"{target}: {metric} {op} {threshold} for {periods} x 5 min",
                "Namespace": namespace, "MetricName": metric, "Statistic": statistic, "Period": 300,
                "EvaluationPeriods": periods, "Threshold": threshold, "ComparisonOperator": OPERATORS[op],
                "TreatMissingData": "breaching" if metric == "StatusCheckFailed" else "notBreaching",
                "Dimensions": [{"Name": d, "Value": v} for d, v, _ in dims],
                "AlarmActions": [{"Ref": topic}],
            }})
        widgets.append({"type": "metric", "width": 12, "height": 6, "properties": {
            "title": target, "region": "${AWS::Region}", "period": 300, "view": "timeSeries",
            "metrics": [[namespace, rule[0], *[x for d, _, p in dims for x in (d, p)]] for rule in rules],
        }})
    for function in functions_without_retention(template):
        for _, group in of_type(out, "AWS::Logs::LogGroup"):
            if refers_to(props(group).get("LogGroupName"), function):
                group["Properties"]["RetentionInDays"] = RETENTION_DAYS
                break
        else:
            put(f"{function}LogGroup", {"Type": "AWS::Logs::LogGroup", "Properties": {
                "LogGroupName": {"Fn::Sub": "/aws/lambda/${" + function + "}"},
                "RetentionInDays": RETENTION_DAYS}})
    if widgets:
        put(DASHBOARD, {"Type": "AWS::CloudWatch::Dashboard", "Properties": {
            "DashboardBody": {"Fn::Sub": json.dumps({"widgets": widgets})}}})
    return out, added
