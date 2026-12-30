"""Synthetic files of an invented parcel tracking service."""
import json


def junit(failed):
    bad = '<failure message="expected 200, got 500"/>' if failed else ""
    return f"""<testsuite name="regression">
  <testcase classname="tracking.api" name="create_parcel"/>
  <testcase classname="tracking.api" name="status_history">{bad}</testcase>
  <testcase classname="tracking.ingest" name="scan_events_deduplicated"/>
</testsuite>"""


def scan(fixed):
    found = [{"VulnerabilityID": "CVE-2026-0002", "PkgName": "libexample-xml", "Severity": "CRITICAL"}]
    if not fixed:
        found.insert(0, {"VulnerabilityID": "CVE-2026-0001", "PkgName": "libexample-ssl", "Severity": "CRITICAL",
                         "FixedVersion": "3.2.1"})
    return json.dumps({"Results": [{"Target": "parcel-api", "Vulnerabilities": found}]}, indent=1)


def plan(fixed):
    return json.dumps({"resource_changes": [
        {"address": "aws_db_instance.parcels", "type": "aws_db_instance",
         "change": {"actions": ["update"] if fixed else ["delete", "create"], "after": {}}},
        {"address": "aws_security_group.api", "type": "aws_security_group",
         "change": {"actions": ["update"], "after": {"ingress": [
             {"from_port": 443, "to_port": 443, "protocol": "tcp", "cidr_blocks": ["0.0.0.0/0"]},
             {"from_port": 22, "to_port": 22, "protocol": "tcp",
              "cidr_blocks": ["10.8.0.0/16" if fixed else "0.0.0.0/0"]}]}}},
    ]}, indent=1)


def k8s(fixed):
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: parcel-api
  namespace: parcels
spec:
  template:
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: api
          image: registry.example.com/parcel-api:{'1.8.0' if fixed else 'latest'}
          resources:
            limits: {{cpu: 500m, memory: 256Mi}}
          readinessProbe:
            httpGet: {{path: /health, port: 8080}}
"""


def job(fixed):
    task = {"task_key": "load_scan_events", "max_retries": 2, "timeout_seconds": 3600}
    body = {"name": "parcel-events-nightly", "tasks": [task]}
    if fixed:
        body["email_notifications"] = {"on_failure": ["oncall@example.com"]}
    else:
        del task["timeout_seconds"]
    return json.dumps(body, indent=1)


def release(fixed):
    return {"date": "2027-01-15", "waivers": "CVE-2026-0002 2027-01-31" if fixed else "",
            "junit": junit(not fixed), "scan": scan(fixed), "plan": plan(fixed), "k8s": k8s(fixed), "job": job(fixed)}


SAMPLES = {"blocked": release(False), "repaired": release(True)}
