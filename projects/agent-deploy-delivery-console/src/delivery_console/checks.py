"""Verify: the engineer's review checklist, run as deterministic checks over the generated artefacts."""
from __future__ import annotations

import re
from typing import Any

from .gen import simulate_build

SECRETISH = r"(TOKEN|SECRET|KEY|PASSWORD)"


def _c(cid: str, area: str, name: str, ok: bool | None, detail: str, source: str = "") -> dict[str, Any]:
    return {"id": cid, "area": area, "name": name, "status": "skip" if ok is None else ("pass" if ok else "fail"),
            "detail": detail, "source": source}


def _line(text: str, rx: str) -> int:
    for i, ln in enumerate(text.splitlines(), 1):
        if re.search(rx, ln):
            return i
    return 1


def check_dockerfile(df: str, f: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    fm = re.search(r"^FROM\s+(\S+)", df, re.M)
    img = fm.group(1) if fm else ""
    tag = img.split(":", 1)[1] if ":" in img else ""
    out.append(_c("D1", "Dockerfile", "Base image pinned", bool(tag) and tag != "latest",
                  f"FROM {img}", f"Dockerfile:{_line(df, '^FROM')}"))
    um = re.findall(r"^USER\s+(\S+)", df, re.M)
    out.append(_c("D2", "Dockerfile", "Runs as non-root", bool(um) and um[-1] not in ("root", "0"),
                  f"USER {um[-1] if um else '(none)'}", f"Dockerfile:{_line(df, '^USER')}"))
    em = re.search(r"^EXPOSE\s+(\d+)", df, re.M)
    out.append(_c("D3", "Dockerfile", "EXPOSE matches the port the app listens on", bool(em) and int(em.group(1)) == f["port"],
                  f"EXPOSE {em.group(1) if em else '(none)'}, app listens on {f['port']}", f"Dockerfile:{_line(df, '^EXPOSE')}"))
    bad = [i for i, ln in enumerate(df.splitlines(), 1)
           if (re.match(rf"\s*(ARG|ENV)\s+\w*{SECRETISH}", ln, re.I)
               or ("_authToken" in ln and "--mount=type=secret" not in ln))]
    out.append(_c("D4", "Dockerfile", "No secret baked into an image layer", not bad,
                  "a credential is written into a layer" if bad else "secrets only via build secret mounts or none",
                  f"Dockerfile:{bad[0]}" if bad else ""))
    hm = re.search(r"^HEALTHCHECK.*", df, re.M)
    want = f"{f['port']}{f['health_path']}"
    out.append(_c("D6", "Dockerfile", "Container healthcheck probes the app's health route", bool(hm) and want in hm.group(0),
                  f"expects {want}", f"Dockerfile:{_line(df, '^HEALTHCHECK')}"))
    return out


def check_terraform(tf: str, f: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    rm = re.search(r'region\s*=\s*"([^"]+)"', tf)
    out.append(_c("T1", "Terraform", "Region matches the customer's data rule", bool(rm) and rm.group(1) == f["region"],
                  f"region {rm.group(1) if rm else '(none)'}, required {f['region']}", f"main.tf:{_line(tf, 'region')}"))
    tags = dict(re.findall(r'^\s*(owner|cost-center|env)\s*=\s*"([^"]*)"', tf, re.M))
    ok = {"owner", "cost-center", "env"} <= set(tags) and tags.get("cost-center") == f["cost_center"]
    out.append(_c("T2", "Terraform", "Required tags present, cost center correct", ok,
                  f"tags {sorted(tags)}, cost center {tags.get('cost-center', '(none)')} (notes: {f['cost_center']})",
                  f"main.tf:{_line(tf, 'default_tags')}"))
    pm = re.search(r"containerPort\s*=\s*(\d+)", tf)
    out.append(_c("T3", "Terraform", "Container port matches the app", bool(pm) and int(pm.group(1)) == f["port"],
                  f"containerPort {pm.group(1) if pm else '(none)'}, app listens on {f['port']}",
                  f"main.tf:{_line(tf, 'containerPort')}"))
    im = re.search(r'image\s*=\s*"[^"]+:([^"]+)"', tf)
    out.append(_c("T4", "Terraform", "Image tag pinned, not latest", bool(im) and im.group(1) != "latest",
                  f"tag {im.group(1) if im else '(none)'}", f"main.tf:{_line(tf, 'image =')}"))
    out.append(_c("T5", "Terraform", "Security group not open to the internet", "0.0.0.0/0" not in tf,
                  "ingress only from the load balancer's security group" if "0.0.0.0/0" not in tf else "0.0.0.0/0 ingress",
                  f"main.tf:{_line(tf, '0.0.0.0/0')}" if "0.0.0.0/0" in tf else ""))
    wild = re.search(r'(Action|Resource)\s*=\s*\[?\s*"(\*|[\w-]+:\*)"', tf)
    out.append(_c("T6", "Terraform", "IAM policy has no wildcards", not wild,
                  f"wildcard in {wild.group(1)}" if wild else "actions and resources named exactly",
                  f"main.tf:{_line(tf, 'Action|Resource')}"))
    dm = re.search(r"desired_count\s*=\s*(\d+)", tf)
    out.append(_c("T7", "Terraform", "Enough copies for the uptime rule", bool(dm) and int(dm.group(1)) >= f["min_tasks"],
                  f"desired_count {dm.group(1) if dm else '(none)'}, notes require {f['min_tasks']}",
                  f"main.tf:{_line(tf, 'desired_count')}"))
    plain = set(re.findall(r'\{ name = "(\w+)", value = ', tf))
    via = set(re.findall(r'\{ name = "(\w+)", valueFrom = ', tf))
    need = {e["name"] for e in f["repo"]["secret_envs"]}
    out.append(_c("T8", "Terraform", "Secrets come from the secrets manager", need <= via and not (need & plain),
                  f"secrets {sorted(need) or 'none'}; plain environment {sorted(plain)}", f"main.tf:{_line(tf, 'secrets')}"))
    out.append(_c("T9", "Terraform", "Logs are shipped", "logConfiguration" in tf, "awslogs driver configured"
                  if "logConfiguration" in tf else "no logConfiguration", f"main.tf:{_line(tf, 'logConfiguration')}"))
    hp = re.search(r'health_check\s*\{\s*path\s*=\s*"([^"]+)"', tf)
    if hp:
        out.append(_c("T10", "Terraform", "Target-group health path is the app's health route", hp.group(1) == f["health_path"],
                      f"probe {hp.group(1)}, app serves {f['health_path']}", f"main.tf:{_line(tf, 'health_check')}"))
    else:
        out.append(_c("T10", "Terraform", "Target-group health path is the app's health route", None,
                      "target group is customer-owned; its health path cannot be seen from this artefact: the smoke test decides"))
    return out


def check_workflow(wf: str) -> list[dict[str, Any]]:
    static = re.search(r"AWS_(ACCESS_KEY_ID|SECRET_ACCESS_KEY)", wf)
    return [
        _c("W1", "Workflow", "Short-lived OIDC role, no stored AWS keys", "role-to-assume" in wf and not static,
           "role-to-assume" if not static else "static AWS keys", f"deploy.yml:{_line(wf, 'role-to-assume|AWS_')}"),
        _c("W2", "Workflow", "Plan job runs before apply", bool(re.search(r"apply:\s*\n\s*needs:\s*plan", wf)),
           "apply needs plan", f"deploy.yml:{_line(wf, 'apply:')}"),
        _c("W3", "Workflow", "Apply sits behind the production approval environment", "environment: production" in wf,
           "environment: production", f"deploy.yml:{_line(wf, 'environment')}"),
    ]


def run(artefacts: dict[str, str], f: dict[str, Any], repo: dict[str, str]) -> dict[str, Any]:
    df = artefacts["Dockerfile"]
    checks = check_dockerfile(df, f)
    b = simulate_build(df, repo, f)
    checks.insert(4, _c("D5", "Dockerfile", "Image builds", b["ok"], b["log"][-1] if b["ok"] else b["log"][-2], "build log"))
    checks += check_terraform(artefacts["main.tf"], f) + check_workflow(artefacts[".github/workflows/deploy.yml"])
    failing = [c["id"] for c in checks if c["status"] == "fail"]
    return {"checks": checks, "failing": failing, "ready": not failing}
