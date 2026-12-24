"""Raw log events in the shape their sources write them, and the alert fields computed from them. All values are invented."""

import ipaddress
import json
import re
from datetime import datetime

OWN_NETWORKS = [ipaddress.ip_network("198.51.100.0/24")]
GITOPS_USER = "system:serviceaccount:argocd:argocd-application-controller"
CHANGE_RE = re.compile(r"\bCHG-\d+\b")


def cloudtrail_admin() -> dict:
    issuer = {"type": "Role", "arn": "arn:aws:iam::111122223333:role/ci-deployer", "accountId": "111122223333", "userName": "ci-deployer"}
    return {"source": "AWS CloudTrail", "records": [{
        "eventVersion": "1.09",
        "userIdentity": {
            "type": "AssumedRole", "arn": "arn:aws:sts::111122223333:assumed-role/ci-deployer/build-7741", "accountId": "111122223333",
            "sessionContext": {"sessionIssuer": issuer, "attributes": {"creationDate": "2026-03-05T02:11:09Z", "mfaAuthenticated": "false"}}},
        "eventTime": "2026-03-05T02:14:51Z", "eventSource": "iam.amazonaws.com", "eventName": "AttachRolePolicy", "awsRegion": "us-east-1",
        "sourceIPAddress": "203.0.113.77", "userAgent": "aws-cli/2.17.9 md/prompt#off os/linux lang/python#3.11.9",
        "requestParameters": {"roleName": "ci-deployer", "policyArn": "arn:aws:iam::aws:policy/AdministratorAccess"},
        "responseElements": None, "readOnly": False, "eventType": "AwsApiCall", "managementEvent": True,
        "recipientAccountId": "111122223333", "eventCategory": "Management"}]}


def _cloudtrail_fields(ev: dict) -> dict:
    r = ev["records"][0]
    ticket = CHANGE_RE.search(r["userIdentity"]["arn"])
    admin = r["eventName"] == "AttachRolePolicy" and r["requestParameters"]["policyArn"].endswith("/AdministratorAccess")
    return {"target": "iam:" + r["requestParameters"]["roleName"], "change": "admin_policy" if admin else "other",
            "via_terraform": "Terraform/" in r["userAgent"], "ticket": ticket.group(0) if ticket else None,
            "unknown_ip": not any(ipaddress.ip_address(r["sourceIPAddress"]) in n for n in OWN_NETWORKS)}


def kubernetes_binding() -> dict:
    return {"source": "Kubernetes audit log", "records": [
        {"kind": "Event", "apiVersion": "audit.k8s.io/v1", "level": "Request", "stage": "ResponseComplete",
         "requestURI": "/apis/rbac.authorization.k8s.io/v1/clusterrolebindings", "verb": "create",
         "user": {"username": "oncall-laptop", "groups": ["system:authenticated"]}, "sourceIPs": ["203.0.113.41"],
         "userAgent": "kubectl/v1.30.2 (linux/amd64)",
         "objectRef": {"resource": "clusterrolebindings", "name": "rolebinding-debug", "apiGroup": "rbac.authorization.k8s.io", "apiVersion": "v1"},
         "responseStatus": {"code": 201},
         "requestObject": {
             "kind": "ClusterRoleBinding", "apiVersion": "rbac.authorization.k8s.io/v1",
             "metadata": {"name": "rolebinding-debug", "annotations": {}},
             "subjects": [{"kind": "ServiceAccount", "name": "debug", "namespace": "prod"}],
             "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": "ClusterRole", "name": "cluster-admin"}},
         "requestReceivedTimestamp": "2026-03-05T09:02:10.114Z"},
        {"kind": "Event", "apiVersion": "audit.k8s.io/v1", "level": "Metadata", "stage": "ResponseComplete",
         "requestURI": "/api/v1/namespaces/prod/secrets", "verb": "list",
         "user": {"username": "system:serviceaccount:prod:debug", "groups": ["system:serviceaccounts"]}, "sourceIPs": ["198.51.100.23"],
         "userAgent": "curl/8.5.0", "objectRef": {"resource": "secrets", "namespace": "prod", "apiVersion": "v1"},
         "responseStatus": {"code": 200}, "requestReceivedTimestamp": "2026-03-05T09:06:44.902Z"}]}


def _kubernetes_fields(ev: dict) -> dict:
    bind, later = ev["records"][0], ev["records"][1:]
    obj = bind["requestObject"]
    sub = obj["subjects"][0]
    account = f"system:serviceaccount:{sub['namespace']}:{sub['name']}"
    ticket = CHANGE_RE.search(obj["metadata"]["annotations"].get("change-ticket", ""))
    return {"target": f"eks:{sub['namespace']}/{obj['metadata']['name']}", "role": obj["roleRef"]["name"],
            "via_gitops": bind["user"]["username"] == GITOPS_USER, "ticket": ticket.group(0) if ticket else None,
            "reads_secrets": any(r["user"]["username"] == account and r["objectRef"]["resource"] == "secrets"
                                 and r["verb"] in ("get", "list", "watch") and r["responseStatus"]["code"] == 200 for r in later)}


def okta_after_exit() -> dict:
    def rec(kind: str, message: str, at: str) -> dict:
        return {"eventType": kind, "version": "0", "severity": "INFO", "displayMessage": message, "published": at,
                "actor": {"type": "User", "alternateId": "r.vale@seatmarket.example"},
                "client": {"ipAddress": "203.0.113.90", "userAgent": {"os": "Mac OS X", "browser": "CHROME"}},
                "outcome": {"result": "SUCCESS"}}
    return {"source": "Okta System Log, with the exit date from HR and downloads from the file store", "records": [
        rec("user.session.start", "User login to Okta", "2026-03-03T19:20:31.000Z"),
        rec("user.session.start", "User login to Okta", "2026-03-05T22:47:02.000Z"),
        rec("user.session.access_admin_app", "User accessing Okta admin app", "2026-03-05T22:48:15.000Z")],
        "hr": {"exit_date": "2026-03-02"}, "file_store": {"downloaded_mb_after_exit": 900}}


def _okta_fields(ev: dict) -> dict:
    exit_day = datetime.fromisoformat(ev["hr"]["exit_date"]).date()
    ok = [(r, datetime.fromisoformat(r["published"]).date()) for r in ev["records"] if r["outcome"]["result"] == "SUCCESS"]
    after = [(r, d) for r, d in ok if d > exit_day]
    logins = [d for r, d in after if r["eventType"] == "user.session.start"]
    return {"target": "okta:" + ev["records"][0]["actor"]["alternateId"].split("@")[0],
            "days_since_exit": (max(logins) - exit_day).days if logins else 0, "signins_after_exit": len(logins),
            "admin_apps": any(r["eventType"] == "user.session.access_admin_app" for r, _ in after),
            "downloads_mb": ev["file_store"]["downloaded_mb_after_exit"]}


# Which line of the event decides which fact in policy.py.
SOURCES = {
    "AWS CloudTrail": (_cloudtrail_fields, {
        "records.0.requestParameters.policyArn": "C1", "records.0.userAgent": "C2", "records.0.userIdentity.arn": "C3",
        "records.0.sourceIPAddress": "C4"}),
    "Kubernetes audit log": (_kubernetes_fields, {
        "records.0.requestObject.roleRef.name": "K1", "records.0.user.username": "K2", "records.0.requestObject.metadata.annotations": "K3",
        "records.1.objectRef.resource": "K4"}),
    "Okta System Log": (_okta_fields, {
        "records.0.published": "I1", "records.1.published": "I1", "hr.exit_date": "I1", "records.2.eventType": "I2",
        "file_store.downloaded_mb_after_exit": "I3"}),
}


def _source(ev: dict) -> tuple:
    return SOURCES[ev["source"].split(",")[0]]


def fields(ev: dict) -> dict:
    return _source(ev)[0](ev)


def lines(ev: dict) -> list[dict]:
    """The event as indented JSON, one entry per line, with the fact id on each line that decides one."""
    marks = _source(ev)[1]
    out: list[dict] = []

    def walk(v, path: str, pad: str, head: str, tail: str) -> None:
        fact = marks.get(path, "")
        if isinstance(v, dict | list) and v:
            a, b = "{}" if isinstance(v, dict) else "[]"
            out.append({"t": pad + head + a, "fact": fact})
            items = list(v.items()) if isinstance(v, dict) else [(i, x) for i, x in enumerate(v)]
            for i, (k, x) in enumerate(items):
                walk(x, f"{path}.{k}".lstrip("."), pad + "  ", f"{json.dumps(k)}: " if isinstance(v, dict) else "", "," if i < len(items) - 1 else "")
            out.append({"t": pad + b + tail, "fact": ""})
        else:
            out.append({"t": pad + head + json.dumps(v) + tail, "fact": fact})

    walk({k: v for k, v in ev.items() if k != "source"}, "", "", "", "")
    return out
