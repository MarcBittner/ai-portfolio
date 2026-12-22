"""Production readiness review of a Kubernetes manifest and a Terraform file. Both are parsed, never applied."""
import io
import re

import hcl2
import yaml

SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY", re.IGNORECASE)
WIDE_ACTION = re.compile(r'"(\*|[a-z0-9-]+:\*)"')


def _finding(level: str, where: str, problem: str, fix: str) -> dict:
    return {"level": level, "where": where, "problem": problem, "fix": fix}


def check_manifest(text: str) -> list[dict]:
    try:
        docs = [d for d in yaml.safe_load_all(text) if isinstance(d, dict)]
    except yaml.YAMLError as e:
        line = getattr(getattr(e, "problem_mark", None), "line", -1) + 1
        return [_finding("blocker", "Kubernetes", f"YAML does not parse (line {line})", "Fix the syntax")]
    deployments = [d for d in docs if d.get("kind") == "Deployment"]
    if not deployments:
        return [_finding("blocker", "Kubernetes", "No Deployment found", "Add the Deployment")]
    out = []
    try:
        for dep in deployments:
            spec = dep["spec"]
            pod = spec["template"]["spec"]
            if int(spec.get("replicas", 1)) < 2:
                out.append(_finding("blocker", "Kubernetes", "One replica: any node upgrade takes the service down",
                                    "Set replicas to 2 or more"))
            for c in pod["containers"]:
                image = str(c.get("image", ""))
                if image.endswith(":latest") or ":" not in image.split("/")[-1]:
                    out.append(_finding("blocker", "Kubernetes", "Image is not pinned, so a rollback is unclear",
                                        "Use a version tag instead of latest"))
                if "readinessProbe" not in c:
                    out.append(_finding("blocker", "Kubernetes", "No readiness probe: traffic reaches a cold pod",
                                        "Add readinessProbe"))
                if "livenessProbe" not in c:
                    out.append(_finding("warning", "Kubernetes", "No liveness probe", "Add livenessProbe"))
                res = c.get("resources") or {}
                if not res.get("requests") or not (res.get("limits") or {}).get("memory"):
                    out.append(_finding("warning", "Kubernetes", "No resource requests or memory limit",
                                        "Set requests and a memory limit"))
                for env in c.get("env") or []:
                    if SECRET_NAME.search(str(env.get("name", ""))) and env.get("value") is not None:
                        out.append(_finding("blocker", "Kubernetes", f"{env['name']} is written in the manifest",
                                            "Use valueFrom.secretKeyRef"))
            if not (pod.get("securityContext") or {}).get("runAsNonRoot"):
                out.append(_finding("warning", "Kubernetes", "Pod may run as root", "Set runAsNonRoot: true"))
    except (KeyError, TypeError, ValueError, AttributeError):
        return [_finding("blocker", "Kubernetes", "Deployment is missing spec, template or containers",
                         "Restore the Deployment structure")]
    if not any(d.get("kind") == "PodDisruptionBudget" for d in docs):
        out.append(_finding("blocker", "Kubernetes", "No PodDisruptionBudget: a drain can evict every pod",
                            "Add a PodDisruptionBudget"))
    return out


def check_terraform(text: str) -> list[dict]:
    try:
        tree = hcl2.load(io.StringIO(text + "\n"))
    except Exception:  # noqa: BLE001 - the parser raises several unrelated types
        return [_finding("blocker", "Terraform", "Terraform does not parse", "Fix the syntax")]
    resources = [(kind, body) for block in tree.get("resource", []) for kind, named in block.items()
                 for body in named.values()]
    out = []
    for kind, body in resources:
        if kind == "aws_db_instance":
            if body.get("multi_az") is not True:
                out.append(_finding("blocker", "Terraform", "Database is in one availability zone",
                                    "Set multi_az = true"))
            if not body.get("backup_retention_period"):
                out.append(_finding("blocker", "Terraform", "Database has no backups",
                                    "Set backup_retention_period = 7"))
            if body.get("deletion_protection") is not True:
                out.append(_finding("warning", "Terraform", "Database can be deleted by one apply",
                                    "Set deletion_protection = true"))
            if body.get("storage_encrypted") is not True:
                out.append(_finding("blocker", "Terraform", "Database storage is not encrypted",
                                    "Set storage_encrypted = true"))
        if kind in ("aws_iam_role_policy", "aws_iam_policy"):
            policy = str(body.get("policy", "")).replace("'", '"')
            actions = re.findall(r'"?Action"?\s*[:=]\s*(\[[^\]]*\]|"[^"]*")', policy)
            if any(WIDE_ACTION.search(a) for a in actions):
                out.append(_finding("blocker", "Terraform", "IAM policy allows every action of a service",
                                    "List only the actions the service uses"))
    if not any(kind == "aws_cloudwatch_metric_alarm" for kind, _ in resources):
        out.append(_finding("warning", "Terraform", "No alarm: customers will find the outage first",
                            "Add aws_cloudwatch_metric_alarm"))
    return out


def review(manifest: str, terraform: str) -> dict:
    findings = check_manifest(manifest) + check_terraform(terraform)
    blockers = sum(f["level"] == "blocker" for f in findings)
    return {"ready": blockers == 0, "blockers": blockers, "warnings": len(findings) - blockers, "findings": findings}
