"""Fixed checks over the five files of one scheduled release. No model, nothing is run."""
import datetime as dt
import json
import re
from xml.etree import ElementTree

import yaml

MAX = 60_000
NAME = re.compile(r"[a-z0-9]([a-z0-9.-]{0,60}[a-z0-9])?\Z")
DATA_TYPES = ("aws_db_instance", "aws_rds_cluster", "aws_s3_bucket", "aws_opensearch_domain", "aws_ebs_volume",
              "aws_dynamodb_table", "aws_efs_file_system", "databricks_catalog", "databricks_schema")
FIELDS = {"junit": "Test results", "scan": "Image scan", "plan": "Terraform plan", "k8s": "Kubernetes manifests",
          "job": "Databricks job"}


class BadInput(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


class NoAlias(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("YAML aliases are not accepted")
        return super().compose_node(parent, index)


def finding(level, rule, source, subject, problem, fix):
    return {"level": level, "rule": rule, "source": source, "subject": subject, "problem": problem, "fix": fix}


def load_json(text):
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def tests(text, _):
    if "<!" in text.replace("<![CDATA[", "").replace("<!--", ""):
        raise ValueError("DOCTYPE and entity declarations are not accepted")
    cases = list(ElementTree.fromstring(text).iter("testcase"))
    if not cases:
        raise ValueError("no <testcase> elements found")
    bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
    out = [finding("block", "test-failed", "junit", f"{c.get('classname', '')}.{c.get('name', '')}",
                   "Regression test failed.", "Fix the code or the test and run the suite again.") for c in bad]
    skipped = sum(c.find("skipped") is not None for c in cases)
    if skipped:
        out.append(finding("warn", "test-skipped", "junit", f"{skipped} of {len(cases)} tests",
                           "Skipped tests prove nothing about this release.", "Run them or record why not."))
    return out, f"{len(cases) - len(bad) - skipped} of {len(cases)} tests passed"


def scan(text, ctx):
    data = load_json(text)
    if "Results" not in data:
        raise ValueError("no Results key; expected `trivy image --format json`")
    out, count = [], 0
    for result in data["Results"] or []:
        for v in result.get("Vulnerabilities") or []:
            count += 1
            severity, cve, fixed = v["Severity"], v["VulnerabilityID"], v.get("FixedVersion")
            if severity not in ("CRITICAL", "HIGH"):
                continue
            subject = f"{cve} in {v.get('PkgName', '?')}"
            waiver = ctx["waivers"].get(cve)
            if waiver and waiver >= ctx["date"]:
                out.append(finding("warn", "scan-waived", "scan", subject, f"{severity}, waived until {waiver}.",
                                   "Close it before the waiver ends."))
                continue
            expired = f" The waiver ended {waiver}." if waiver else ""
            fix = f"Upgrade to {fixed} and rebuild." if fixed else "No fix yet: record a dated waiver with an owner."
            level, rule = ("block", "scan-critical") if severity == "CRITICAL" else ("warn", "scan-high")
            out.append(finding(level, rule, "scan", subject, f"{severity} vulnerability.{expired}", fix))
    return out, f"vulnerabilities read: {count}"


def plan(text, _):
    data = load_json(text)
    if "resource_changes" not in data:
        raise ValueError("no resource_changes key; expected `terraform show -json tfplan`")
    out, changed = [], 0
    for r in data["resource_changes"]:
        actions, kind, address = r["change"]["actions"], r["type"], r["address"]
        if actions == ["no-op"] or actions == ["read"]:
            continue
        changed += 1
        after = r["change"].get("after") or {}
        if "delete" in actions:
            word = "replaced" if "create" in actions else "destroyed"
            if kind in DATA_TYPES:
                out.append(finding("block", "tf-destroy-data", "plan", address,
                                   f"This data store would be {word}.",
                                   "Add `prevent_destroy`, or take a snapshot and move the data first."))
            else:
                out.append(finding("warn", "tf-destroy", "plan", address, f"Would be {word}.", "Confirm on purpose."))
        rules = after.get("ingress") or ([after] if kind == "aws_security_group_rule" else [])
        for rule in rules:
            low, high = rule.get("from_port"), rule.get("to_port")
            public = "0.0.0.0/0" in (rule.get("cidr_blocks") or [])
            every = str(rule.get("protocol")) == "-1"
            if public and rule.get("type", "ingress") == "ingress" and low is not None and high is not None and (
                    every or any(low <= p <= high for p in (22, 3389, 5432, 9200))):
                out.append(finding("block", "tf-open-admin-port", "plan", address,
                                   f"An administration or database port ({low}-{high}) is open to 0.0.0.0/0.",
                                   "Limit cidr_blocks to the VPN or bastion range."))
    return out, f"resources changing: {changed}"


def workloads(text):
    docs = [d for d in yaml.load_all(text, Loader=NoAlias) if d is not None]
    found = []
    for d in docs:
        if d["kind"] in ("Deployment", "StatefulSet", "DaemonSet"):
            meta = d["metadata"]
            name, space = str(meta["name"]), str(meta.get("namespace", "default"))
            if not NAME.match(name) or not NAME.match(space):
                raise ValueError(f"{name!r} or {space!r} is not a valid Kubernetes name")
            found.append((d["kind"].lower(), name, space, d["spec"]["template"]["spec"]))
    if not found:
        raise ValueError("no Deployment, StatefulSet or DaemonSet found")
    return found


def k8s(text, _):
    out = []
    loads = workloads(text)
    for kind, name, _space, spec in loads:
        for c in spec["containers"]:
            subject = f"{kind}/{name}, container {c['name']}"
            image = str(c["image"])
            tail = image.rsplit("/", 1)[-1]
            if "@sha256:" not in image and (":" not in tail or tail.endswith(":latest")):
                out.append(finding("block", "k8s-image-tag", "k8s", subject, f"Image {image} has no fixed tag.",
                                   "Pin a version or digest, so a rollback brings back the same code."))
            if "limits" not in (c.get("resources") or {}):
                out.append(finding("warn", "k8s-no-limits", "k8s", subject, "No resource limits.", "Set limits."))
            if "readinessProbe" not in c:
                out.append(finding("warn", "k8s-no-readiness", "k8s", subject, "No readiness probe.",
                                   "Add one, or the rollout reports success before the app can serve."))
            security = {**(spec.get("securityContext") or {}), **(c.get("securityContext") or {})}
            if not security.get("runAsNonRoot"):
                out.append(finding("warn", "k8s-root", "k8s", subject, "May run as root.", "Set runAsNonRoot: true."))
    return out, f"workloads read: {len(loads)}"


def job(text, _):
    data = load_json(text)
    tasks = data.get("tasks")
    if not tasks:
        raise ValueError("no tasks; expected the settings of a Jobs API 2.1 job")
    out = []
    name = str(data.get("name", "job"))

    def warn(rule, subject, problem, fix):
        out.append(finding("warn", rule, "job", subject, problem, fix))

    for t in tasks:
        key = t["task_key"]
        if t.get("existing_cluster_id"):
            warn("job-all-purpose", key, "Runs on a shared all-purpose cluster.", "Use a job cluster.")
        if not t.get("max_retries"):
            warn("job-no-retry", key, "A lost Spark executor fails the night run.", "Set max_retries.")
        if not (t.get("timeout_seconds") or data.get("timeout_seconds")):
            warn("job-no-timeout", key, "A hung Spark stage runs until someone notices.", "Set timeout_seconds.")
    if not (data.get("email_notifications") or {}).get("on_failure") and not data.get("webhook_notifications"):
        warn("job-silent", name, "Nobody is told when it fails.", "Add an on_failure notification.")
    return out, f"tasks read: {len(tasks)}, job {name}"


CHECKS = {"junit": tests, "scan": scan, "plan": plan, "k8s": k8s, "job": job}


def waivers(text):
    out = {}
    for line in text.splitlines():
        if line.strip():
            parts = line.split()
            out[parts[0]] = dt.date.fromisoformat(parts[1]).isoformat()
    return out


def check(release):
    try:
        date = dt.date.fromisoformat(release["date"]).isoformat()
    except ValueError:
        raise BadInput("date", "Release date must look like 2027-01-15.") from None
    try:
        ctx = {"date": date, "waivers": waivers(release["waivers"])}
    except (ValueError, IndexError):
        raise BadInput("waivers", "Waivers: one per line, `CVE-ID 2027-01-31`.") from None
    findings, gates = [], []
    for field, run in CHECKS.items():
        text = release[field]
        if not text.strip():
            findings.append(finding("block", "input-missing", field, FIELDS[field],
                                    "Not provided, so nothing was checked.", "Attach the file."))
            gates.append({"field": field, "name": FIELDS[field], "state": "block", "read": "missing"})
            continue
        if len(text) > MAX:
            raise BadInput(field, f"{FIELDS[field]}: over {MAX} characters.")
        try:
            found, read = run(text, ctx)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, yaml.YAMLError,
                ElementTree.ParseError) as e:
            what = f"missing key {e}" if isinstance(e, KeyError) else str(e).split("\n")[0][:160]
            raise BadInput(field, f"{FIELDS[field]}: could not be read ({what}).") from None
        levels = {f["level"] for f in found}
        state = "block" if "block" in levels else "warn" if levels else "pass"
        findings += found
        gates.append({"field": field, "name": FIELDS[field], "state": state, "read": read})
    findings.sort(key=lambda f: f["level"] != "block")
    levels = {f["level"] for f in findings}
    verdict = "NO-GO" if "block" in levels else "GO WITH WARNINGS" if levels else "GO"
    return {"verdict": verdict, "date": date, "gates": gates, "findings": findings}
