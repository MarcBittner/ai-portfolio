"""Move legacy CodePipeline/CodeBuild releases onto GitHub Actions: stage mapping, task-definition templating,
and a deterministic deploy simulation with automatic rollback to the previous task-definition revision."""

from __future__ import annotations

import json
import random

from . import pipeline

LEGACY: dict[str, dict] = {
    "claims-api": {
        "title": "claims-api: CodeCommit source, CodeBuild docker build, ECS deploy",
        "service": "claims-api",
        "cluster": "claims-prod",
        "family": "claims-api",
        "previous_revision": 41,
        "cpu": 512,
        "memory": 1024,
        "container_port": 8080,
        "health_path": "/health",
        "secrets": {"DB_PASSWORD": "arn:aws:secretsmanager:us-east-1:333344445555:secret:claims/prod/db-abc123", "JWT_SIGNING_KEY": "arn:aws:secretsmanager:us-east-1:333344445555:secret:claims/prod/jwt-def456"},
        "environment": {"APP_ENV": "production", "PORT": "8080", "LOG_LEVEL": "info"},
        "source": {"provider": "CodeCommit", "repo": "claims-api", "branch": "main"},
        "build": {"project": "claims-api-build", "image_tag": "latest", "buildspec": "buildspec.yml"},
        "deploy": {"provider": "CodeDeployToECS", "appspec": "appspec.yaml", "taskdef": "taskdef.json"},
    },
    "notifications-worker": {
        "title": "notifications-worker: CodeCommit source, CodeBuild, ECS deploy with a background queue",
        "service": "notifications-worker",
        "cluster": "claims-prod",
        "family": "notifications-worker",
        "previous_revision": 17,
        "cpu": 256,
        "memory": 512,
        "container_port": None,
        "health_path": "/health",
        "secrets": {"DB_PASSWORD": "arn:aws:secretsmanager:us-east-1:333344445555:secret:notifications/prod/db-789abc"},
        "environment": {"APP_ENV": "production", "QUEUE": "notifications", "LOG_LEVEL": "info"},
        "source": {"provider": "CodeCommit", "repo": "notifications-worker", "branch": "main"},
        "build": {"project": "notifications-worker-build", "image_tag": "latest", "buildspec": "buildspec.yml"},
        "deploy": {"provider": "CodeDeployToECS", "appspec": "appspec.yaml", "taskdef": "taskdef.json"},
    },
}

DEPLOYS: dict[str, dict] = {
    "claims-api-healthy": {
        "title": "claims-api: routine image release, all gates hold",
        "legacy": "claims-api",
        "guided": True,
        "base_p99": 180.0,
        "err_reg": 0.05,
        "start_failure": 0.0,
        "expect": ("promoted", 42),
    },
    "claims-api-wrong-health-path": {
        "title": "claims-api: new image serves /healthz instead of /health",
        "legacy": "claims-api",
        "guided": True,
        "base_p99": 180.0,
        "err_reg": 0.2,
        "start_failure": 0.45,
        "expect": ("rolled_back", 41),
    },
    "notifications-worker-memory-leak": {
        "title": "notifications-worker: memory leak surfaces under queue load",
        "legacy": "notifications-worker",
        "guided": True,
        "base_p99": 240.0,
        "err_reg": 0.9,
        "start_failure": 0.15,
        "expect": ("rolled_back", 17),
    },
    "notifications-worker-clean": {
        "title": "notifications-worker: clean release of the retry fix",
        "legacy": "notifications-worker",
        "guided": False,
        "base_p99": 240.0,
        "err_reg": 0.04,
        "start_failure": 0.0,
        "expect": ("promoted", 18),
    },
}

STAGES = [("10%", 10, 2, 2), ("50%", 50, 4, 3), ("100%", 100, 4, 3)]
GATES = {"error_rate_pct": 1.5, "p99_ceiling_ms": 600.0, "p99_relative": 1.35, "min_healthy_ratio": 1.0, "max_start_failures": 0}
ROLLBACK_MIN = 2


def task_definition(legacy_name: str, digest: str = "sha256:REPLACE_WITH_DIGEST") -> dict:
    """Render the ECS task-definition template used by the deploy job. Secrets are references, never values."""
    src = LEGACY[legacy_name]
    image = f"ghcr.io/platform/{src['service']}@{digest}"
    container = {
        "name": src["service"],
        "image": image,
        "essential": True,
        "readonlyRootFilesystem": True,
        "user": "1001:1001",
        "environment": [{"name": k, "value": v} for k, v in sorted(src["environment"].items())],
        "secrets": [{"name": k, "valueFrom": v} for k, v in sorted(src["secrets"].items())],
        "logConfiguration": {"logDriver": "awslogs", "options": {"awslogs-group": f"/ecs/{src['cluster']}/{src['service']}", "awslogs-region": "us-east-1", "awslogs-stream-prefix": "ecs"}},
    }
    if src["container_port"] is not None:
        container["portMappings"] = [{"containerPort": src["container_port"], "protocol": "tcp"}]
        container["healthCheck"] = {"command": ["CMD-SHELL", f"curl -fsS http://127.0.0.1:{src['container_port']}{src['health_path']} || exit 1"], "interval": 15, "retries": 3, "startPeriod": 30}
    return {
        "family": src["family"],
        "networkMode": "awsvpc",
        "requiresCompatibilities": ["FARGATE"],
        "cpu": str(src["cpu"]),
        "memory": str(src["memory"]),
        "executionRoleArn": f"arn:aws:iam::333344445555:role/{src['service']}-execution",
        "taskRoleArn": f"arn:aws:iam::333344445555:role/{src['service']}-task",
        "containerDefinitions": [container],
    }


def _stage(name: str, pct: int, bake_min: int, desired: int, dep: dict, new_rev: int) -> dict:
    rng = random.Random(f"{dep['legacy']}:{name}")
    frac = pct / 100
    start_failures = min(desired, round(dep["start_failure"] * desired))
    healthy = desired - start_failures
    p99 = dep["base_p99"] * (1 + dep["err_reg"] * frac * 0.6) * (1 + rng.gauss(0, 0.02))
    err = max(0.0, 0.2 + dep["err_reg"] * frac * 4.0 + rng.gauss(0, 0.08))
    gates = []

    def gate(gid: str, label: str, limit: float, value: float, ok: bool) -> None:
        gates.append({"id": gid, "label": label, "limit": limit, "value": round(value, 3), "status": "pass" if ok else "fail"})

    gate("min_healthy", "healthy tasks match desired", desired, healthy, healthy >= desired * GATES["min_healthy_ratio"])
    gate("start_failures", "tasks that exited on start", GATES["max_start_failures"], start_failures, start_failures <= GATES["max_start_failures"])
    gate("error_rate_pct", "ALB 5xx rate (%)", GATES["error_rate_pct"], err, err <= GATES["error_rate_pct"])
    gate("p99_ceiling_ms", "p99 latency ceiling (ms)", GATES["p99_ceiling_ms"], p99, p99 <= GATES["p99_ceiling_ms"])
    gate("p99_relative", "p99 vs baseline (ratio)", GATES["p99_relative"], p99 / dep["base_p99"], p99 / dep["base_p99"] <= GATES["p99_relative"])
    failed = [g["id"] for g in gates if g["status"] == "fail"]
    return {"name": name, "traffic_pct": pct, "bake_min": bake_min, "desired": desired, "healthy": healthy, "revision": new_rev,
            "p99_ms": round(p99, 2), "err_pct": round(err, 3), "gates": gates, "decision": "rollback" if failed else "continue", "breached": failed}


def _deploy_scenario(dep_name: str) -> dict:
    dep = DEPLOYS[dep_name]
    src = LEGACY[dep["legacy"]]
    new_rev = src["previous_revision"] + 1
    stages, outcome, rolled_at, minutes, active = [], "promoted", None, 0, new_rev
    for name, pct, bake, desired in STAGES:
        st = _stage(name, pct, bake, desired, dep, new_rev)
        stages.append(st)
        if st["decision"] == "rollback":
            outcome, rolled_at, active = "rolled_back", name, src["previous_revision"]
            minutes += bake + ROLLBACK_MIN
            break
        minutes += bake
    last = stages[-1]
    return {
        "scenario": dep_name,
        "title": dep["title"],
        "legacy": dep["legacy"],
        "service": src["service"],
        "cluster": src["cluster"],
        "family": src["family"],
        "previous_revision": src["previous_revision"],
        "new_revision": new_rev,
        "active_revision": active,
        "outcome": outcome,
        "rolled_back_at": rolled_at,
        "stages": stages,
        "minutes": minutes,
        "breached": last["breached"],
        "rollback_command": f"aws ecs update-service --cluster {src['cluster']} --service {src['service']} --task-definition {src['family']}:{src['previous_revision']} --force-new-deployment" if outcome == "rolled_back" else None,
        "rollback_seconds": ROLLBACK_MIN * 60 if outcome == "rolled_back" else None,
    }


def run(dep_name: str) -> dict:
    dep = DEPLOYS[dep_name]
    src = LEGACY[dep["legacy"]]
    gen = pipeline.generate(src["service"])
    mapping = [
        {"legacy": f"CodePipeline source ({src['source']['provider']} {src['source']['repo']}@{src['source']['branch']})", "actions": "on.push.branches: [main] + actions/checkout@v4"},
        {"legacy": f"CodeBuild project {src['build']['project']} ({src['build']['buildspec']})", "actions": "reusable workflow_call job build: docker build and push, output digest"},
        {"legacy": f"CodeBuild image tag: {src['build']['image_tag']}", "actions": "immutable tag by commit SHA, promote the pushed digest"},
        {"legacy": "CodePipeline artifact store S3 bucket", "actions": "GitHub Actions artifact between jobs; image lives in the registry by digest"},
        {"legacy": f"CodeDeployToECS deploy ({src['deploy']['appspec']} + {src['deploy']['taskdef']})", "actions": "deploy job: render task definition from the digest, update the ECS service, wait for stability"},
        {"legacy": "Manual rollback in the ECS console", "actions": "deploy.sh --rollback-on-failure: restore the previous task-definition revision"},
        {"legacy": "No OIDC: build and deploy share one IAM user", "actions": "GitHub OIDC with one deploy role per environment"},
    ]
    sim = _deploy_scenario(dep_name)
    return {
        **sim,
        "mapping": mapping,
        "workflow_files": gen["files"],
        "task_definition": task_definition(dep["legacy"]),
        "task_definition_note": "The image is replaced at deploy time with ghcr.io/platform/<service>@<digest> from the build job output; secrets are Secrets Manager references.",
    }


def render_taskdef_text(legacy_name: str) -> str:
    return json.dumps(task_definition(legacy_name), indent=2)
