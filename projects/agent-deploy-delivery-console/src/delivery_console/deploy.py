"""Deploy: plan with a hash, a gated apply into a simulated customer account, smoke checks, diagnosis."""
from __future__ import annotations

import hashlib
import re
from typing import Any


def plan_hash(artefacts: dict[str, str]) -> str:
    h = hashlib.sha256()
    for k in sorted(artefacts):
        h.update(k.encode() + artefacts[k].encode())
    return h.hexdigest()[:12]


def plan(artefacts: dict[str, str]) -> dict[str, Any]:
    tf = artefacts["main.tf"]
    add = re.findall(r'^resource "(\w+)" "(\w+)"', tf, re.M)
    reads = re.findall(r'^data "(\w+)" "(\w+)"', tf, re.M)
    return {"hash": plan_hash(artefacts), "add": [f"{a}.{b}" for a, b in add], "read": [f"{a}.{b}" for a, b in reads],
            "summary": f"Plan: {len(add)} to add, 0 to change, 0 to destroy."
                       + (f" Reads {len(reads)} customer-owned resource(s)." if reads else "")}


def _state(artefacts: dict[str, str], f: dict[str, Any]) -> dict[str, Any]:
    tf = artefacts["main.tf"]
    own = re.search(r'health_check\s*\{\s*path\s*=\s*"([^"]+)"', tf)
    return {
        "region": re.search(r'region\s*=\s*"([^"]+)"', tf).group(1),
        "desired": int(re.search(r"desired_count\s*=\s*(\d+)", tf).group(1)),
        "container_port": int(re.search(r"containerPort\s*=\s*(\d+)", tf).group(1)),
        "tg_owner": "agent" if own else "customer",
        "tg_health_path": own.group(1) if own else f["notes"].get("customer_health_path", {}).get("value", "/"),
        "logs": "logConfiguration" in tf,
    }


def smoke(artefacts: dict[str, str], f: dict[str, Any]) -> dict[str, Any]:
    st = _state(artefacts, f)
    routes = {r["path"] for r in f["repo"]["routes"]}
    probe_ok = st["tg_health_path"] in routes
    port_ok = st["container_port"] == f["port"]
    checks = [
        {"id": "S1", "name": "Service reaches steady state", "ok": True,
         "detail": f"{st['desired']} of {st['desired']} tasks running"},
        {"id": "S2", "name": "Target group probes the app and gets 200", "ok": probe_ok and port_ok,
         "detail": f"GET {st['tg_health_path']} -> {200 if probe_ok else 404} ({st['tg_owner']}-owned target group)"},
        {"id": "S3", "name": "Region is the one the customer requires", "ok": st["region"] == f["region"], "detail": st["region"]},
        {"id": "S4", "name": "Logs are arriving", "ok": st["logs"], "detail": f"/ecs/{f['slug']}"},
    ]
    log = [f"12:01:02 ecs service {f['slug']}: registered 2 targets in {st['region']}"]
    if probe_ok and port_ok:
        log += [f"12:01:37 elbv2 target 10.0.4.21:{f['port']} state=healthy GET {st['tg_health_path']} -> 200",
                f"12:01:42 ecs service {f['slug']} has reached a steady state"]
    elif not probe_ok:
        log += [f"12:01:37 elbv2 target 10.0.4.21:{f['port']} state=unhealthy reason=Target.ResponseCodeMismatch "
                f"GET {st['tg_health_path']} -> 404",
                "12:02:07 elbv2 target 10.0.4.21 state=unhealthy GET " + st["tg_health_path"] + " -> 404",
                f"12:02:37 ecs service {f['slug']}: task failed ELB health checks and was stopped"]
    else:
        log += [f"12:01:37 elbv2 target 10.0.4.21:{f['port']} state=unhealthy reason=Target.FailedHealthChecks "
                "connect: connection refused"]
    ok = all(c["ok"] for c in checks)
    return {"ok": ok, "checks": checks, "log": log, "diagnosis": None if ok else diagnose("\n".join(log), f)}


SIGNATURES = [
    ("image_pull", r"CannotPullContainerError", "The task could not pull its image.",
     "Check the ECR repository exists in this region and the execution role can pull from it.", None),
    ("secret_missing", r"ResourceInitializationError|unable to pull secrets", "A secret the task needs could not be read.",
     "Create the secret in the secrets manager and allow the execution role to read exactly that ARN.", None),
    ("oom", r"OutOfMemory|exit code 137|OOMKilled", "The container was killed for using more memory than it has.",
     "Raise the task memory one step and re-plan.", None),
    ("health_path_mismatch", r"ResponseCodeMismatch|GET \S+ -> 404", "The load balancer's health check asks for a path the app does not serve.",
     "Add an alias route for the probed path to the app (a reviewed code change), or ask the platform team to repoint "
     "the target group.", "health_alias"),
    ("port_mismatch", r"connection refused", "Nothing is listening on the port the load balancer targets.",
     "Align containerPort, the security group and the app's listen port.", None),
    ("sg_blocked", r"Target\.Timeout|i/o timeout", "Probes time out before reaching the container.",
     "Allow the load balancer's security group on the container port.", None),
]


def diagnose(log: str, f: dict[str, Any] | None = None) -> dict[str, Any]:
    for cause, rx, meaning, fix, patch in SIGNATURES:
        if re.search(rx, log):
            ev = [{"n": i, "line": ln} for i, ln in enumerate(log.splitlines(), 1) if re.search(rx, ln)][:3]
            out = {"cause": cause, "meaning": meaning, "fix": fix, "evidence": ev, "patch": None, "note": None}
            if patch == "health_alias":
                pm = re.search(r"GET (/[\w-]+) -> 404", log)
                path = pm.group(1) if pm else "/health"
                out["patch"] = f"health_alias:{path}"
                if f and f["notes"].get("customer_health_path"):
                    n = f["notes"]["customer_health_path"]
                    out["note"] = {"id": n["source"], "quote": n["quote"]}
            return out
    healthy = bool(re.search(r"steady state", log)) and "unhealthy" not in log
    return {"cause": "healthy" if healthy else "inconclusive",
            "meaning": "All smoke checks passed." if healthy else "No known failure signature matched.",
            "fix": "" if healthy else "Collect the target group and task stop reasons before changing anything.",
            "evidence": [], "patch": None, "note": None}


PATCH_RX = re.compile(r"^health_alias:(/[A-Za-z0-9_-]{1,32})$")


def apply_patches(repo: dict[str, str], patches: list[str]) -> dict[str, str]:
    out = dict(repo)
    for p in patches:
        m = PATCH_RX.match(p)
        if not m:
            continue
        path = m.group(1)
        if "app/main.py" in out and f'"{path}"' not in out["app/main.py"]:
            fn = re.search(r'@app\.get\("(/health\w*)"\)\ndef (\w+)', out["app/main.py"])
            target = fn.group(2) if fn else "healthz"
            out["app/main.py"] += f'\n\n@app.get("{path}")\ndef health_alias():\n    return {target}()\n'
        elif "server.js" in out and f'"{path}"' not in out["server.js"]:
            out["server.js"] += f'app.get("{path}", (req, res) => res.json({{ ok: true }}));\n'
    return out
