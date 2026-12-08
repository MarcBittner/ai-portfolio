"""Seeded synthetic telemetry for a multi-tenant provisioning platform.

One generator per incident class. The investigator never sees the class name; it only
sees metrics, logs, traces, deploy events and annotations, shaped like what a workflow
engine, a GKE node pool, an API gateway and a columnar store would emit. Seeds vary onset,
noise and decoy signals, so a rule that fits one seed does not automatically fit the next.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

N = 60
STEPS = [
    ("create_namespace", "gke"),
    ("terraform_apply", "terraform-runner"),
    ("register_route", "kong-gateway"),
    ("init_schema", "clickhouse"),
    ("seed_config", "provisioner"),
    ("smoke_test", "provisioner"),
]
TENANTS = [
    ("aurora", "enterprise"), ("birch", "enterprise"), ("cedar", "enterprise"),
    ("delta", "standard"), ("ember", "standard"), ("fjord", "standard"),
    ("granite", "standard"), ("harbor", "standard"), ("iris", "starter"),
    ("juniper", "starter"), ("kestrel", "starter"), ("lumen", "starter"),
]
SCENARIOS = {
    "bad-deploy": "Provisioning success rate fell after a gateway rollout",
    "saturation": "Provisioning runs are slow and some never start",
    "dependency-failure": "Onboarding stalls at the analytics schema step",
    "noisy-alert": "Provisioning latency alert paged five times in an hour",
    "config-drift": "Provisioning fails for tenants on the newest region template",
    "false-alarm": "Provisioning latency spiked and the success-rate alert fired",
}
GUIDED = ["bad-deploy", "saturation", "false-alarm"]


@dataclass
class Incident:
    scenario: str
    seed: int
    onset: int
    alert: dict
    metrics: dict[str, list[float]]
    logs: list[dict]
    traces: list[dict]
    deploys: list[dict]
    annotations: list[dict]
    affected: list[str]
    drift: list[dict] = field(default_factory=list)
    slo_success: float = 0.99


def _series(rng, base, noise, start=None, level=None, ramp=1, n=N, clamp=(0.0, 1e9)):
    out = []
    for i in range(n):
        v = base
        if start is not None and i >= start:
            frac = min(1.0, (i - start + 1) / ramp)
            v = base + (level - base) * frac
        v += rng.gauss(0, noise)
        out.append(round(min(max(v, clamp[0]), clamp[1]), 4))
    return out


def _trace(rng, tid, tenant, failed_step=None, err="", slow_step=None, slow_ms=0):
    spans, ok = [], True
    for name, comp in STEPS:
        ms = int(rng.uniform(300, 1400))
        st = "ok"
        if name == slow_step:
            ms += slow_ms
        if name == failed_step:
            st, ok = "error", False
            ms += int(rng.uniform(3000, 9000))
            spans.append({"step": name, "component": comp, "ms": ms, "status": st, "error": err})
            break
        spans.append({"step": name, "component": comp, "ms": ms, "status": st, "error": ""})
    return {"id": f"t{tid}", "tenant": tenant, "ok": ok, "spans": spans}


def _log(logs, t, level, comp, msg, tenant=""):
    logs.append({"id": f"l{len(logs) + 1}", "t": t, "level": level, "component": comp,
                 "tenant": tenant, "msg": msg})


def _noise_logs(rng, logs, onset):
    for t in sorted(rng.sample(range(0, N), 8)):
        _log(logs, t, "INFO", "provisioner",
             f"workflow run completed tenant={rng.choice(TENANTS)[0]} steps=6")
    if rng.random() < 0.5:
        _log(logs, rng.randrange(2, onset - 5), "WARN", "kong-gateway",
             "upstream response slower than 800ms route=/v1/health")


def build(scenario: str, seed: int = 0) -> Incident:
    if scenario not in SCENARIOS:
        raise KeyError(scenario)
    rng = random.Random(f"{scenario}:{seed}")
    onset = 36 + rng.randrange(0, 6)
    hard = seed >= 3
    severe = seed >= 6
    names = [t for t, _ in TENANTS]
    n_aff = rng.randrange(3, 6)
    affected = sorted(rng.sample(names, n_aff))
    logs: list[dict] = []
    deploys: list[dict] = [
        {"id": "d1", "t": rng.randrange(2, 10), "component": "provisioner",
         "version": "v3.8.1", "previous": "v3.8.0", "note": "dependency bump"},
    ]
    annotations: list[dict] = []
    drift: list[dict] = []
    m = {
        "success_rate": _series(rng, 0.995, 0.002, clamp=(0, 1)),
        "p95_provision_s": _series(rng, 42, 3),
        "kong_5xx_rate": _series(rng, 0.004, 0.002, clamp=(0, 1)),
        "node_cpu_util": _series(rng, 0.55, 0.04, clamp=(0, 1)),
        "pods_pending": _series(rng, 0.5, 0.5, clamp=(0, 99)),
        "clickhouse_up": [1.0] * N,
        "tf_drift_resources": [0.0] * N,
        "alert_firing": [0.0] * N,
        "load_test_active": [0.0] * N,
    }
    _noise_logs(rng, logs, onset)
    traces: list[dict] = []
    tid = 0

    def run_traces(failed_step=None, err="", slow_step=None, slow_ms=0):
        nonlocal tid
        for t in names:
            tid += 1
            bad = t in affected
            traces.append(_trace(rng, tid, t, failed_step if bad else None, err,
                                 slow_step if bad else None, slow_ms))

    if scenario == "bad-deploy":
        ver = f"v2.{14 + seed}.0"
        dt = onset - rng.randrange(3, 9)
        deploys.append({"id": "d2", "t": dt, "component": "kong-gateway", "version": ver,
                        "previous": f"v2.{13 + seed}.4", "note": "route validation rewrite"})
        m["success_rate"] = _series(rng, 0.995, 0.002, onset, 0.71, 2, clamp=(0, 1))
        m["kong_5xx_rate"] = _series(rng, 0.004, 0.002, onset, 0.29, 2, clamp=(0, 1))
        m["p95_provision_s"] = _series(rng, 42, 3, onset, 88, 3)
        m["alert_firing"] = _series(rng, 0, 0, onset + 1, 1)
        for k, t in enumerate(affected):
            if severe or (hard and k % 2):
                continue
            _log(logs, onset + k, "ERROR", "kong-gateway",
                 f"route registration rejected: invalid upstream spec ({ver})", t)
        if not hard:
            _log(logs, dt + 1, "INFO", "kong-gateway", f"rollout {ver} complete, 3/3 pods ready")
        if rng.random() < 0.6:
            m["node_cpu_util"] = _series(rng, 0.55, 0.04, onset, 0.72, 4, clamp=(0, 1))
        run_traces("register_route", "kong: 400 invalid upstream spec")
        alert = {"name": "provision-success-rate-low", "since": onset + 1,
                 "text": "success rate below 0.95 for 3 min"}
    elif scenario == "saturation":
        m["node_cpu_util"] = _series(rng, 0.55, 0.04, onset - 6, 0.97, 6, clamp=(0, 1))
        m["pods_pending"] = _series(rng, 0.5, 0.5, onset - 3, 14, 3, clamp=(0, 99))
        m["p95_provision_s"] = _series(rng, 42, 3, onset - 2, 140, 5)
        m["success_rate"] = _series(rng, 0.995, 0.002, onset, 0.93, 4, clamp=(0, 1))
        m["alert_firing"] = _series(rng, 0, 0, onset + 1, 1)
        for k, t in enumerate(affected):
            if severe or (hard and k % 2):
                continue
            _log(logs, onset - 2 + k, "WARN", "gke",
                 "FailedScheduling: 0/6 nodes available: insufficient cpu", t)
        _log(logs, onset + 1, "WARN", "gke", "node pool provisioning-pool at max size 6")
        if rng.random() < 0.7:
            deploys.append({"id": "d2", "t": onset - 28, "component": "kong-gateway",
                            "version": "v2.13.4", "previous": "v2.13.3", "note": "tls cipher update"})
        run_traces(None, "", "create_namespace", 14000)
        alert = {"name": "provision-p95-high", "since": onset + 1,
                 "text": "p95 provisioning time above 90s for 5 min"}
    elif scenario == "dependency-failure":
        m["clickhouse_up"] = _series(rng, 1, 0, onset, 0.0, 1)
        m["success_rate"] = _series(rng, 0.995, 0.002, onset, 0.62, 2, clamp=(0, 1))
        m["p95_provision_s"] = _series(rng, 42, 3, onset, 120, 3)
        m["alert_firing"] = _series(rng, 0, 0, onset + 1, 1)
        for k, t in enumerate(affected):
            if severe or (hard and k % 2):
                continue
            _log(logs, onset + k, "ERROR", "clickhouse",
                 "connection refused: clickhouse-replica-2:9000", t)
        _log(logs, onset - 1, "WARN", "clickhouse", "replica clickhouse-replica-2 heartbeat lost")
        if rng.random() < 0.6:
            deploys.append({"id": "d2", "t": onset - 3, "component": "terraform-runner",
                            "version": "v1.9.2", "previous": "v1.9.1", "note": "plugin cache"})
        run_traces("init_schema", "clickhouse: connection refused")
        alert = {"name": "provision-success-rate-low", "since": onset + 1,
                 "text": "success rate below 0.95 for 3 min"}
    elif scenario == "noisy-alert":
        m["p95_provision_s"] = [round(v + (14 if (i // 3) % 2 else 0) + rng.gauss(0, 2), 2)
                                for i, v in enumerate(m["p95_provision_s"])]
        period = 4 if severe else 3
        for i in range(onset - 22, N):
            m["alert_firing"][i] = 1.0 if (i // period) % 2 == 0 else 0.0
        _log(logs, onset - 20, "INFO", "alerting", "alert provision-p95-high fired threshold=50s")
        for k in range(4):
            _log(logs, onset - 14 + k * 5, "INFO", "alerting",
                 "alert provision-p95-high resolved, then fired again")
        if hard:
            _log(logs, onset + 2, "WARN", "provisioner", "retrying seed_config attempt=2")
        run_traces(None)
        affected = []
        alert = {"name": "provision-p95-high", "since": onset - 20,
                 "text": "p95 provisioning time above 50s (fired 5 times in 60 min)"}
    elif scenario == "config-drift":
        drift = [{"id": "x1", "resource": "google_project_iam_member.provisioner_sa",
                  "change": "role roles/container.admin removed outside Terraform",
                  "changed_by": "console"},
                 {"id": "x2", "resource": "google_compute_firewall.tenant_ingress",
                  "change": "source range widened outside Terraform", "changed_by": "console"}]
        m["tf_drift_resources"] = _series(rng, 0, 0, onset - 10, 2, 1)
        m["success_rate"] = _series(rng, 0.995, 0.002, onset, 0.55, 2, clamp=(0, 1))
        m["p95_provision_s"] = _series(rng, 42, 3, onset, 75, 3)
        m["alert_firing"] = _series(rng, 0, 0, onset + 1, 1)
        for k, t in enumerate(affected):
            if severe or (hard and k % 2):
                continue
            _log(logs, onset + k, "ERROR", "terraform-runner",
                 "apply failed: 403 permission denied container.clusters.update; "
                 "state drift detected on google_project_iam_member.provisioner_sa", t)
        if rng.random() < 0.6:
            deploys.append({"id": "d2", "t": onset - 12, "component": "terraform-runner",
                            "version": "v1.9.2", "previous": "v1.9.1", "note": "plugin cache"})
        run_traces("terraform_apply", "terraform: 403 permission denied")
        alert = {"name": "provision-success-rate-low", "since": onset + 1,
                 "text": "success rate below 0.95 for 3 min"}
    else:
        annotations.append({"id": "a1", "t": onset - 1, "text":
                            "scheduled: provisioning load test (platform team, 10 synthetic tenants, 12 min)"})
        m["load_test_active"] = _series(rng, 0, 0, onset - 1, 1, 1)
        for i in range(onset + 12, N):
            m["load_test_active"][i] = 0.0
        m["p95_provision_s"] = _series(rng, 42, 3, onset - 1, 79, 2)
        for i in range(onset + 12, N):
            m["p95_provision_s"][i] = round(42 + rng.gauss(0, 3), 2)
        m["success_rate"] = _series(rng, 0.995, 0.002, onset, 0.975, 2, clamp=(0, 1))
        for i in range(onset + 12, N):
            m["success_rate"][i] = round(0.995 + rng.gauss(0, 0.002), 4)
        m["alert_firing"] = [1.0 if onset + 1 <= i < onset + 10 else 0.0 for i in range(N)]
        _log(logs, onset - 1, "INFO", "provisioner", "burst of 10 workflow runs tenant=synthetic-*")
        if hard:
            annotations[0]["text"] = "scheduled job" if severe else "load test"
        run_traces(None)
        affected = []
        alert = {"name": "provision-success-rate-low", "since": onset + 1,
                 "text": "success rate below 0.99 for 2 min"}

    logs.sort(key=lambda x: x["t"])
    for i, row in enumerate(logs):
        row["id"] = f"l{i + 1}"
    return Incident(scenario, seed, onset, alert, m, logs, traces, deploys, annotations,
                    affected, drift)
