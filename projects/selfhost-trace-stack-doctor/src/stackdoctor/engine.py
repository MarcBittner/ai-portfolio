"""Compose audit, checked patch, log triage and capacity plan. Everything here is deterministic; the model only phrases the results."""

from __future__ import annotations

import json
import math
import re

import yaml

SECRET_KEYS = re.compile(r"(SECRET|SALT|ENCRYPTION_KEY|PASSWORD|REDIS_AUTH)$")
WEAK = {"changeme", "mysecret", "mysalt", "postgres", "clickhouse", "password", "secret", "admin", "myredissecret"}
DATA_STORES = ("clickhouse", "redis", "postgres")
SEV = {"high": 0, "medium": 1, "low": 2}
CUSTOMER_ONLY = {"URL_LOCALHOST"}


def _env(svc: dict) -> dict:
    e = svc.get("environment") or {}
    if isinstance(e, list):
        e = dict(x.split("=", 1) for x in e if "=" in x)
    return {str(k): str(v) for k, v in e.items()}


def _is_ref(v: str) -> bool:
    return v.startswith("${")


def _weak(key: str, v: str) -> bool:
    if _is_ref(v):
        return False
    if key == "ENCRYPTION_KEY":
        return not re.fullmatch(r"[0-9a-fA-F]{64}", v) or len(set(v)) < 4
    return v.lower() in WEAK or len(v) < 16


def _role(name: str, svc: dict) -> str:
    text = f"{name} {svc.get('image', '')}".lower()
    for r in ("clickhouse", "redis", "postgres"):
        if r in text:
            return r
    if "worker" in text:
        return "worker"
    return "web" if "web" in text else "other"


def _published_public(svc: dict) -> bool:
    return any(not str(p).startswith("127.0.0.1:") for p in svc.get("ports") or [])


def _finding(fid: str, sev: str, svc: str, msg: str, fix: str) -> dict:
    return {"id": fid, "severity": sev, "service": svc, "message": msg, "fix": fix}


def audit(text: str) -> list[dict]:
    try:
        doc = yaml.safe_load(text)
        services = doc["services"]
        assert isinstance(services, dict)
    except (yaml.YAMLError, KeyError, TypeError, AssertionError):
        return [_finding("PARSE", "high", "-", "Not a compose file with a services map.", "Fix the YAML first.")]
    out: list[dict] = []
    roles = {n: _role(n, s) for n, s in services.items()}
    if "worker" not in roles.values():
        out.append(_finding("NO_WORKER", "high", "-", "No worker service: nothing drains the ingestion queue.", "Add the worker service."))
    for name, svc in services.items():
        role = roles[name]
        env = _env(svc)
        for k, v in env.items():
            if SECRET_KEYS.search(k) and _weak(k, v):
                out.append(_finding("SECRET_WEAK", "high", name, f"{k} is a default, short or guessable literal.", f"Move {k} to an environment reference and generate a real value."))
        pw = re.search(r"://[^:/]+:([^@]+)@", env.get("DATABASE_URL", ""))
        if pw and not _is_ref(pw.group(1)) and pw.group(1).lower() in WEAK:
            out.append(_finding("SECRET_WEAK", "high", name, "DATABASE_URL embeds a default password.", "Reference ${PG_PASSWORD}."))
        if re.search(r"://localhost|://127\.", env.get("NEXTAUTH_URL", "")):
            out.append(_finding("URL_LOCALHOST", "medium", name, "NEXTAUTH_URL points at localhost; logins break behind a real hostname.", "Set the public URL (only you know it)."))
        if role in ("web", "worker") and "S3_EVENT_UPLOAD_BUCKET" not in env:
            out.append(_finding("EVENTS_NOT_PERSISTED", "high", name, "No event-upload bucket: accepted events live only in the queue until processed.", "Set S3_EVENT_UPLOAD_BUCKET."))
        if role == "redis":
            cmd = str(svc.get("command", ""))
            m = re.search(r"--maxmemory-policy\s+(\S+)", cmd)
            if m and m.group(1) != "noeviction":
                out.append(_finding("REDIS_EVICTION", "high", name, f"maxmemory-policy {m.group(1)} lets Redis drop queue keys under memory pressure.", "Use noeviction."))
        if role in DATA_STORES and _published_public(svc):
            out.append(_finding("PORT_PUBLIC", "high", name, "Data store port is published on all interfaces.", "Bind to 127.0.0.1 or drop the mapping."))
        if role in ("clickhouse", "postgres") and not svc.get("volumes"):
            out.append(_finding("NO_VOLUME", "high", name, "No volume: data is lost when the container is recreated.", "Mount a named volume."))
        limit = svc.get("mem_limit") or ((svc.get("deploy") or {}).get("resources") or {}).get("limits", {}).get("memory")
        if role in ("clickhouse", "web", "worker") and not limit:
            out.append(_finding("NO_LIMITS", "medium", name, "No memory limit: one spike can take the host down.", "Set mem_limit."))
        image = str(svc.get("image", ""))
        if image and (":" not in image.rsplit("/", 1)[-1] or image.endswith(":latest")):
            out.append(_finding("IMAGE_UNPINNED", "medium", name, "Image tag is latest or missing; upgrades happen by accident.", "Pin a version."))
        if role in DATA_STORES and not svc.get("healthcheck"):
            out.append(_finding("NO_HEALTHCHECK", "low", name, "No healthcheck: dependants start before it is ready.", "Add a healthcheck."))
    return sorted(out, key=lambda f: (SEV[f["severity"]], f["id"], f["service"]))


_HEALTH = {"clickhouse": ["CMD", "wget", "-qO-", "http://localhost:8123/ping"], "redis": ["CMD", "redis-cli", "ping"], "postgres": ["CMD", "pg_isready"]}
_VOL = {"clickhouse": "ch-data:/var/lib/clickhouse", "postgres": "pg-data:/var/lib/postgresql/data"}
_PIN = {"clickhouse": "24.8", "redis": "7.2", "postgres": "16.4"}


def patch(text: str) -> str:
    doc = yaml.safe_load(text)
    services = doc["services"]
    ref = {"NEXTAUTH_SECRET": "${NEXTAUTH_SECRET}", "SALT": "${SALT}", "ENCRYPTION_KEY": "${ENCRYPTION_KEY}", "CLICKHOUSE_PASSWORD": "${CH_PASSWORD}", "REDIS_AUTH": "${REDIS_PASSWORD}"}
    volumes = doc.setdefault("volumes", {})
    for name, svc in services.items():
        role = _role(name, svc)
        if "environment" in svc:
            env = _env(svc)
            for k in list(env):
                if k in ref and _weak(k, env[k]):
                    env[k] = ref[k]
                if k == "DATABASE_URL":
                    env[k] = re.sub(r"(://[^:/]+:)([^@]+)(@)", lambda m: m.group(1) + ("${PG_PASSWORD}" if m.group(2).lower() in WEAK else m.group(2)) + m.group(3), env[k])
            if role in ("web", "worker"):
                env.setdefault("S3_EVENT_UPLOAD_BUCKET", "trace-events")
            svc["environment"] = env
        elif role in ("web", "worker"):
            svc["environment"] = {"S3_EVENT_UPLOAD_BUCKET": "trace-events"}
        if role == "postgres" and isinstance(svc.get("environment"), dict) and str(svc["environment"].get("POSTGRES_PASSWORD", "")).lower() in WEAK:
            svc["environment"]["POSTGRES_PASSWORD"] = "${PG_PASSWORD}"
        if role == "redis":
            cmd = str(svc.get("command", ""))
            cmd = re.sub(r"--maxmemory-policy\s+\S+", "--maxmemory-policy noeviction", cmd)
            cmd = cmd.replace("--requirepass myredissecret", "--requirepass ${REDIS_PASSWORD}")
            svc["command"] = cmd
        if role in DATA_STORES and _published_public(svc):
            svc["ports"] = [p if str(p).startswith("127.0.0.1:") else f"127.0.0.1:{p}" for p in svc["ports"]]
        if role in _VOL and not svc.get("volumes"):
            svc["volumes"] = [_VOL[role]]
            volumes[_VOL[role].split(":")[0]] = {}
        if role in ("clickhouse", "web", "worker") and not (svc.get("mem_limit") or "deploy" in svc):
            svc["mem_limit"] = "4g" if role == "clickhouse" else "1g"
        image = str(svc.get("image", ""))
        if image and (":" not in image.rsplit("/", 1)[-1] or image.endswith(":latest")):
            svc["image"] = image.split(":")[0] + ":" + (_PIN.get(role) or "3.4.1")
        if role in _HEALTH and not svc.get("healthcheck"):
            svc["healthcheck"] = {"test": _HEALTH[role]}
    return yaml.safe_dump(doc, sort_keys=False)


def validate(text: str) -> dict:
    found = audit(text)
    blocking = [f for f in found if f["id"] not in CUSTOMER_ONLY and f["severity"] != "low"]
    customer = [f for f in found if f["id"] in CUSTOMER_ONLY]
    status = "ready" if not found else ("needs-customer" if not blocking and customer else "not-ready")
    return {"findings": found, "blocking": len(blocking), "customer_actions": len(customer), "status": status}


def generate(text: str) -> dict:
    fixed = patch(text)
    return {"patch": fixed, **validate(fixed)}


SIGNATURES = [
    ("QUEUE_KEYS_LOST", re.compile(r"Missing key for job", re.I), "Queue jobs vanish mid-flight (queue keys were evicted).", {"REDIS_EVICTION"}),
    ("CLICKHOUSE_OOM", re.compile(r"MEMORY_LIMIT_EXCEEDED|Code:\s*241", re.I), "ClickHouse ran out of memory on a query or merge.", {"NO_LIMITS"}),
    ("TOO_MANY_PARTS", re.compile(r"Too many parts|Code:\s*252", re.I), "Inserts are arriving faster than merges can fold them.", set()),
    ("WORKER_SATURATED", re.compile(r"cpu\s+\d+%\s+on all", re.I), "The worker pool is CPU-bound and the queue is growing.", set()),
    ("BAD_ENCRYPTION_KEY", re.compile(r"encryption.?key.*(invalid|256|64)", re.I), "The encryption key is malformed.", {"SECRET_WEAK"}),
]
CHECK_QUERY = {"TOO_MANY_PARTS": "SELECT table, count() parts FROM system.parts WHERE active GROUP BY table ORDER BY parts DESC LIMIT 5"}


def triage(logs: str, found: list[dict], plan: dict | None = None) -> list[dict]:
    ids = {f["id"] for f in found}
    out = []
    for cause, rx, meaning, needs in SIGNATURES:
        hit = next((ln.strip() for ln in logs.splitlines() if rx.search(ln)), None)
        if not hit:
            continue
        if cause == "WORKER_SATURATED":
            ok = bool(plan and plan["needed_now"] > plan["running"])
            evidence = f"capacity model needs {plan['needed_now']} workers, {plan['running']} running" if ok and plan else ""
        else:
            ok = bool(needs & ids)
            evidence = ", ".join(sorted(needs & ids))
        out.append({"cause": cause, "meaning": meaning, "line": hit, "confirmed": ok, "evidence": evidence,
                    "next_step": CHECK_QUERY.get(cause, "") if not ok else ""})
    return out


PRICE = {"vcpu_h": 0.04048, "gb_h": 0.004445, "task_vcpu": 1, "task_gb": 2, "ch_gb_month": 0.10, "hours": 730}
TASK_EPS = 250
TARGET_UTIL = 0.6
EVENT_BYTES = 1500
COMPRESSION = 6
RETENTION_MONTHS = 3
SLO = 0.999
MONTH_S = 30 * 86400


def _fsum(*xs: float) -> float:
    return math.fsum(xs)


def _row(events_month: int, peak: float, label: str) -> dict:
    avg = events_month / MONTH_S
    peak_eps = avg * peak
    tasks = max(2, math.ceil(peak_eps / (TASK_EPS * TARGET_UTIL)))
    task_cost = _fsum(PRICE["task_vcpu"] * PRICE["vcpu_h"], PRICE["task_gb"] * PRICE["gb_h"]) * PRICE["hours"]
    storage_gb = events_month * RETENTION_MONTHS * EVENT_BYTES / COMPRESSION / 1e9
    return {"label": label, "events_month": events_month, "avg_eps": round(avg), "peak_eps": round(peak_eps), "workers": tasks,
            "worker_cost": round(tasks * task_cost), "storage_gb": round(storage_gb), "storage_cost": round(storage_gb * PRICE["ch_gb_month"]),
            "total_cost": round(_fsum(tasks * task_cost, storage_gb * PRICE["ch_gb_month"]))}


def capacity(profile: dict) -> dict:
    now = _row(profile["events_month"], profile["peak_factor"], "today")
    tenx = _row(profile["events_month"] * 10, profile["peak_factor"], "10x")
    return {"rows": [now, tenx], "running": profile["running_tasks"], "needed_now": now["workers"], "needed_10x": tenx["workers"],
            "short_now": max(0, now["workers"] - profile["running_tasks"]),
            "assumptions": {"events_per_worker_per_s": TASK_EPS, "target_utilisation": TARGET_UTIL, "event_bytes": EVENT_BYTES,
                            "compression": COMPRESSION, "retention_months": RETENTION_MONTHS, "slo": SLO,
                            "unit_prices": "illustrative, editable in engine.py"}}


def artefacts(plan: dict) -> dict:
    budget = round((1 - SLO) * 30 * 24 * 60, 1)
    monitors = []
    for window, burn in (("1h", 14.4), ("6h", 6.0)):
        thr = round(burn * (1 - SLO), 5)
        monitors.append({
            "name": f"Ingestion error budget burning {burn}x ({window})", "type": "query alert",
            "query": f"sum(last_{window}):sum:trace.ingest.errors{{service:web}}.as_count() / sum:trace.ingest.requests{{service:web}}.as_count() > {thr}",
            "message": f"Burning the {SLO * 100:g}% ingest SLO {burn}x too fast. Runbook: check queue depth and worker CPU.",
            "options": {"thresholds": {"critical": thr}, "notify_no_data": True}})
    monitors.append({"name": "Ingestion queue oldest job over 30 s", "type": "query alert",
                     "query": "avg(last_5m):max:trace.queue.oldest_job_age{service:worker} > 30", "message": "Workers are behind.",
                     "options": {"thresholds": {"critical": 30}}})
    lo, hi = plan["rows"][0]["workers"], plan["needed_10x"]
    tf = (f'resource "aws_appautoscaling_target" "worker" {{\n  service_namespace  = "ecs"\n  scalable_dimension = "ecs:service:DesiredCount"\n'
          f'  resource_id        = "service/${{var.cluster}}/worker"\n  min_capacity       = {lo}\n  max_capacity       = {hi}\n}}\n\n'
          f'resource "aws_appautoscaling_policy" "worker_cpu" {{\n  name               = "worker-cpu"\n  policy_type        = "TargetTrackingScaling"\n'
          f'  service_namespace  = aws_appautoscaling_target.worker.service_namespace\n  scalable_dimension = aws_appautoscaling_target.worker.scalable_dimension\n'
          f'  resource_id        = aws_appautoscaling_target.worker.resource_id\n  target_tracking_scaling_policy_configuration {{\n'
          f'    target_value = {int(TARGET_UTIL * 100)}\n    predefined_metric_specification {{ predefined_metric_type = "ECSServiceAverageCPUUtilization" }}\n'
          f'    scale_in_cooldown = 300\n    scale_out_cooldown = 60\n  }}\n}}\n')
    return {"error_budget_minutes_30d": budget, "monitors": monitors, "terraform": tf,
            "check": {"monitors_parse": all(json.loads(json.dumps(m)) == m for m in monitors), "max_ge_min": hi >= lo}}


def run(c: dict) -> dict:
    plan = capacity(c["profile"])
    found = audit(c["compose"])
    gen = generate(c["compose"])
    return {"findings": found, "patch": gen, "triage": triage(c["logs"], found, plan), "plan": plan, "artefacts": artefacts(plan)}


def facts(c: dict, out: dict) -> dict:
    tri = out["triage"]
    plan = out["plan"]
    return {"scenario": c["name"], "findings": len(out["findings"]), "high": sum(f["severity"] == "high" for f in out["findings"]),
            "causes": [t["cause"] for t in tri if t["confirmed"]], "unconfirmed": [t["cause"] for t in tri if not t["confirmed"]],
            "patch_status": out["patch"]["status"], "running": plan["running"], "needed_now": plan["needed_now"], "needed_10x": plan["needed_10x"],
            "cost_10x": plan["rows"][1]["total_cost"]}


