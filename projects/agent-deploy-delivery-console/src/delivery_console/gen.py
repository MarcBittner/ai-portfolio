"""Implement: the agent writes the Dockerfile, the Terraform and the workflow, builds (simulated) and retries.

The agent's policy is a fixed list of strategies. It cannot invent a new one: when the list is exhausted and the
last attempt still fails it reports itself stuck, and only an engineer's hint adds a strategy.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

ACCOUNT = "111122223333"
HINTS = {
    "secret_mount": re.compile(r"secret[ _-]?mount|buildkit|--mount|mount.*secret", re.I),
    "arg_token": re.compile(r"\bARG\b|build[ -]arg|\bENV\b.*token|bake.*token", re.I),
}


def hint_strategy(hint: str) -> str | None:
    for name, rx in HINTS.items():
        if rx.search(hint):
            return name
    return None


def dockerfile(f: dict[str, Any], strategy: str) -> str:
    r, port, health = f["repo"], f["port"], f["health_path"]
    if r["stack"] == "python":
        return "\n".join([
            "FROM python:3.11.9-slim",
            "RUN useradd --create-home --uid 10001 app",
            "WORKDIR /app",
            "COPY requirements.txt .",
            "RUN pip install --no-cache-dir -r requirements.txt",
            "COPY . .",
            "USER app",
            f"ENV PORT={port}",
            f"EXPOSE {port}",
            f"HEALTHCHECK CMD python -c \"import urllib.request;urllib.request.urlopen('http://127.0.0.1:{port}{health}')\"",
            f"CMD {json.dumps(r['cmd'])}",
        ]) + "\n"
    reg = r.get("private_registry")
    head = ["FROM node:20.12.2-slim", "WORKDIR /app", "COPY package.json package-lock.json .npmrc ./"]
    if strategy == "secret_mount" and reg:
        head.insert(0, "# syntax=docker/dockerfile:1.7")
        head.append("RUN --mount=type=secret,id=npm_token sh -c 'echo \"//" + reg["host"]
                    + "/:_authToken=$(cat /run/secrets/npm_token)\" > /tmp/.npmrc && npm ci --omit=dev --userconfig /tmp/.npmrc'")
    elif strategy == "arg_token" and reg:
        head += ["ARG NPM_TOKEN", "RUN echo \"//" + reg["host"] + "/:_authToken=${NPM_TOKEN}\" >> .npmrc && npm ci --omit=dev"]
    else:
        head.append("RUN npm ci --omit=dev")
    return "\n".join(head + [
        "COPY . .",
        "USER node",
        f"ENV PORT={port}",
        f"EXPOSE {port}",
        f"HEALTHCHECK CMD node -e \"require('http').get('http://127.0.0.1:{port}{health}',"
        "r=>process.exit(r.statusCode==200?0:1))\"",
        f"CMD {json.dumps(r['cmd'])}",
    ]) + "\n"


def release_tag(repo: dict[str, str]) -> str:
    h = hashlib.sha256(json.dumps(repo, sort_keys=True).encode()).hexdigest()[:7]
    return f"1.0.0-{h}"


def terraform(f: dict[str, Any], repo: dict[str, str]) -> str:
    s, region, port, health = f["slug"], f["region"], f["port"], f["health_path"]
    n = f["notes"]
    cust_tg = n.get("customer_target_group", {}).get("value")
    secrets = f["repo"]["secret_envs"]
    img = f"{ACCOUNT}.dkr.ecr.{region}.amazonaws.com/{s}:{release_tag(repo)}"
    secret_arns = [f"arn:aws:secretsmanager:{region}:{ACCOUNT}:secret:{s}/{e['name']}-*" for e in secrets]
    L = [
        'terraform {\n  required_version = ">= 1.6"\n}',
        f'provider "aws" {{\n  region = "{region}"\n  default_tags {{\n    tags = {{\n      owner = "{s}-team"\n'
        f'      cost-center = "{f["cost_center"]}"\n      env = "prod"\n    }}\n  }}\n}}',
        f'resource "aws_ecr_repository" "app" {{\n  name = "{s}"\n  image_tag_mutability = "IMMUTABLE"\n}}',
        f'resource "aws_cloudwatch_log_group" "app" {{\n  name = "/ecs/{s}"\n  retention_in_days = 30\n}}',
        'resource "aws_iam_role" "exec" {\n  name = "' + s + '-exec"\n}',
    ]
    if secret_arns:
        arns = ", ".join(f'"{a}"' for a in secret_arns)
        L.append('resource "aws_iam_role_policy" "exec_secrets" {\n  role = aws_iam_role.exec.id\n'
                 f'  Action = ["secretsmanager:GetSecretValue"]\n  Resource = [{arns}]\n}}')
    L.append('resource "aws_security_group" "app" {\n  name = "' + s + '"\n  ingress {\n'
             f'    from_port = {port}\n    to_port = {port}\n    security_groups = [var.alb_sg_id]\n  }}\n}}')
    if cust_tg:
        L.append(f'data "aws_lb_target_group" "shared" {{\n  name = "{cust_tg}"\n}}')
        tg = "data.aws_lb_target_group.shared.arn"
    else:
        L.append(f'resource "aws_lb_target_group" "app" {{\n  name = "{s}"\n  port = {port}\n  protocol = "HTTP"\n'
                 f'  health_check {{\n    path = "{health}"\n  }}\n}}')
        tg = "aws_lb_target_group.app.arn"
    sec = ",\n".join(f'      {{ name = "{e["name"]}", valueFrom = "arn:aws:secretsmanager:{region}:{ACCOUNT}:secret:{s}/{e["name"]}" }}'
                     for e in secrets)
    env = ",\n".join(f'      {{ name = "{k}", value = "{v}" }}' for k, v in [("PORT", str(port)), ("APP_REGION", region)])
    L.append(f'resource "aws_ecs_task_definition" "app" {{\n  family = "{s}"\n  cpu = 256\n  memory = 512\n'
             f'  container_definitions = {{\n    image = "{img}"\n    containerPort = {port}\n'
             f'    environment = [\n{env}\n    ]\n    secrets = [\n{sec}\n    ]\n'
             f'    logConfiguration = {{ logDriver = "awslogs", group = "/ecs/{s}" }}\n  }}\n}}')
    L.append(f'resource "aws_ecs_service" "app" {{\n  name = "{s}"\n  desired_count = {f["min_tasks"]}\n'
             f'  launch_type = "FARGATE"\n  load_balancer {{\n    target_group_arn = {tg}\n    container_port = {port}\n  }}\n}}')
    return "\n\n".join(L) + "\n"


def workflow(f: dict[str, Any]) -> str:
    region = f["region"]
    return f"""name: deploy
on:
  push:
    branches: [main]
permissions:
  id-token: write
  contents: read
jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::{ACCOUNT}:role/{f['slug']}-deploy
          aws-region: {region}
      - run: terraform plan -out=tfplan
  apply:
    needs: plan
    environment: production
    runs-on: ubuntu-latest
    steps:
      - run: terraform apply tfplan
"""


def simulate_build(df: str, repo: dict[str, str], f: dict[str, Any]) -> dict[str, Any]:
    log = ["#1 [internal] load build definition from Dockerfile"]
    paths = set(repo)
    for i, line in enumerate(df.splitlines(), 1):
        m = re.match(r"COPY\s+(.+)$", line)
        if m:
            parts = m.group(1).split()
            for src in parts[:-1]:
                if src != "." and src not in paths and not any(p.startswith(src.rstrip("/") + "/") for p in paths):
                    log.append(f"ERROR: failed to compute cache key: \"/{src}\" not found (Dockerfile:{i})")
                    return {"ok": False, "log": log, "cause": "copy_missing"}
    reg = f["repo"].get("private_registry")
    if reg and "_authToken" not in df:
        log += ["#6 [4/6] RUN npm ci --omit=dev",
                "#6 1.4 npm ERR! code E401",
                f"#6 1.4 npm ERR! 401 Unauthorized - GET https://{reg['host']}/{reg['scope']}%2frecords - authentication token required",
                "ERROR: process \"npm ci --omit=dev\" did not complete successfully: exit code 1"]
        return {"ok": False, "log": log, "cause": "registry_auth"}
    log.append("#9 naming to image done")
    return {"ok": True, "log": log, "cause": ""}


def strategies(f: dict[str, Any], hints: list[str]) -> tuple[list[str], list[dict[str, Any]]]:
    base = ["plain"] + (["arg_token"] if f["repo"].get("private_registry") else [])
    seen = []
    for h in hints:
        s = hint_strategy(h)
        seen.append({"hint": h, "understood": s})
        if s and s not in base:
            base.append(s)
    return base, seen


def implement(f: dict[str, Any], repo: dict[str, str], hints: list[str], check_dockerfile) -> dict[str, Any]:
    order, seen = strategies(f, hints)
    attempts: list[dict[str, Any]] = []
    df = ""
    for n, s in enumerate(order, 1):
        df = dockerfile(f, s)
        b = simulate_build(df, repo, f)
        failing = [c["id"] for c in check_dockerfile(df, f) if c["status"] == "fail"]
        ok = b["ok"] and not failing
        attempts.append({"n": n, "strategy": s, "build_ok": b["ok"], "build_log": b["log"], "failing": failing, "ok": ok})
        if ok:
            break
    ok = attempts[-1]["ok"]
    out = {"attempts": attempts, "hints": seen, "stuck": None,
           "artefacts": {"Dockerfile": df, "main.tf": terraform(f, repo), ".github/workflows/deploy.yml": workflow(f)}}
    if not ok:
        last = attempts[-1]
        out["stuck"] = {
            "tried": [a["strategy"] for a in attempts],
            "reason": "no strategy left: every approach the agent knows has been tried",
            "failing": last["failing"] or [simulate_build(df, repo, f)["cause"]],
            "build_log": last["build_log"],
        }
    return out
