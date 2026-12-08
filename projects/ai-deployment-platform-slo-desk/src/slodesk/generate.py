"""Synthetic platform telemetry: 90 one-minute samples per tag, regenerated from (scenario, seed)."""
from __future__ import annotations

import random

from . import slo

N = 90
START_MIN = 14 * 60
BASE = 30

SCENARIOS = {
    "bad-deploy": ("Bad release of the inference gateway", "bad_deploy", True),
    "gpu-saturation": ("GPU pool saturated by a traffic surge", "gpu_saturation", True),
    "dependency-failure": ("Chain RPC provider degraded", "dependency_failure", False),
    "noisy-alert": ("Burn-rate page from a two-minute spike", "noisy_alert", True),
    "config-drift": ("Autoscaler limit changed outside GitOps", "config_drift", False),
    "false-alarm": ("GPU node alert during approved maintenance", "false_alarm", False),
}

SERVICES = {
    "deploy-api": {"tier": 0, "label": "Deployment API", "deps": ["inference-gw"]},
    "inference-gw": {"tier": 0, "label": "Inference gateway (GPU-backed)", "deps": []},
    "rpc-proxy": {"tier": 1, "label": "Multi-chain RPC proxy", "deps": ["rpc-provider"]},
    "build-pipeline": {"tier": 2, "label": "Build pipeline", "deps": []},
}


def hhmm(t: int) -> str:
    m = START_MIN + t
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


def _spec(tag, unit, desc, kind, nom, sd, svc, lo=None, hi=None, ints=False, noise=None):
    return {"id": tag, "svc": svc, "unit": unit, "desc": desc, "kind": kind, "nom": nom, "sd": sd,
            "lo": lo, "hi": hi, "int": ints, "noise": sd if noise is None else noise}


def _specs():
    d = SERVICES
    def hi_err(svc):
        return round(14.4 * (100 - slo.TIERS[d[svc]["tier"]]["slo"]), 3)
    return [
        _spec("deploy-api.error_rate", "%", "deploy API error rate", "error", 0.02, 0.01, "deploy-api", hi=hi_err("deploy-api")),
        _spec("inference-gw.error_rate", "%", "inference gateway error rate", "error", 0.03, 0.01, "inference-gw",
              hi=hi_err("inference-gw")),
        _spec("inference-gw.p99_ms", "ms", "inference gateway p99 latency", "latency", 420, 25, "inference-gw", hi=800),
        _spec("inference-gw.rps", "req/s", "inference gateway request rate", "traffic", 1200, 40, "inference-gw"),
        _spec("inference-gw.replicas", "pods", "inference gateway replicas", "capacity", 24, 0.3, "inference-gw", ints=True),
        _spec("gpu-pool-a.util", "%", "GPU pool utilisation", "gpu", 62, 3, "inference-gw", hi=95),
        _spec("gpu-pool-a.mem_pct", "%", "GPU memory used", "gpu", 58, 1.5, "inference-gw", hi=90),
        _spec("gpu-pool-a.temp_c", "C", "GPU temperature", "gpu", 66, 1, "inference-gw", hi=85),
        _spec("gpu-pool-a.xid_count", "/min", "GPU XID errors", "gpu", 0, 0.1, "inference-gw", noise=0, hi=1),
        _spec("gpu-pool-a.nodes_ready", "nodes", "GPU nodes Ready", "node", 12, 0.2, "inference-gw", lo=12, noise=0, ints=True),
        _spec("k8s.pending_pods", "pods", "pods pending scheduling", "k8s", 1, 0.4, "inference-gw", hi=8, ints=True),
        _spec("k8s.pod_restarts", "/min", "pod restarts", "k8s", 0.2, 0.2, "inference-gw", hi=2),
        _spec("rpc-proxy.error_rate", "%", "RPC proxy error rate", "error", 0.05, 0.02, "rpc-proxy", hi=hi_err("rpc-proxy")),
        _spec("rpc-eth.block_lag", "blocks", "Ethereum RPC node block lag", "chain", 1, 0.5, "rpc-proxy", hi=10),
        _spec("rpc-eth.peers", "peers", "Ethereum RPC node peers", "chain", 48, 1, "rpc-proxy", lo=20, ints=True),
        _spec("rpc-sol.slot_lag", "slots", "Solana RPC node slot lag", "chain", 2, 0.8, "rpc-proxy", hi=20),
        _spec("postgres.conn_pct", "%", "Postgres connections used", "db", 41, 2, "deploy-api", hi=85),
        _spec("redis.latency_ms", "ms", "Redis command latency", "db", 0.8, 0.1, "deploy-api", hi=5),
    ]


def _ramp(i, start, length, delta):
    return 0.0 if i < start else delta * min(1.0, (i - start + 1) / length)


def _step(i, start, delta, end=None):
    return delta if i >= start and (end is None or i < end) else 0.0


def _alarm_time(series, spec, consec, start):
    lo, hi = spec["lo"], spec["hi"]
    run = 0
    for i in range(start, len(series)):
        bad = (hi is not None and series[i] > hi) or (lo is not None and series[i] < lo)
        run = run + 1 if bad else 0
        if run >= consec:
            return i
    return None


def build(scenario: str, seed: int) -> dict:
    title, _truth, _guided = SCENARIOS[scenario]
    rng = random.Random(f"{scenario}:{seed}")
    o = rng.randint(40, 52)
    specs = {s["id"]: s for s in _specs()}
    shape: dict = {}
    ev: list[dict] = []
    alarm_tag, alarm_text, consec = "", "", 2

    def event(t, svc, kind, text, **extra):
        ev.append({"t": t, "time": hhmm(t), "svc": svc, "kind": kind, "text": text, **extra})

    mag = rng.uniform(0.8, 1.2)
    if scenario == "bad-deploy":
        rev = f"{rng.randrange(16**7):07x}"
        event(o - 1, "inference-gw", "deploy", f"ArgoCD sync inference-gw to revision {rev} (model-server 2.9.0, was 2.8.3)")
        shape["inference-gw.error_rate"] = lambda i: _step(i, o, 8.0 * mag)
        shape["deploy-api.error_rate"] = lambda i: _step(i, o + 1, 0.5 * mag)
        shape["inference-gw.p99_ms"] = lambda i: _step(i, o, 380 * mag)
        shape["gpu-pool-a.mem_pct"] = lambda i: _step(i, o, 24 * mag)
        shape["k8s.pod_restarts"] = lambda i: _step(i, o, 8.0 * mag)
        shape["gpu-pool-a.xid_count"] = lambda i: _step(i, o + 1, 3)
        alarm_tag, alarm_text = "inference-gw.error_rate", "Burn-rate page: inference-gw error budget burning"
    elif scenario == "gpu-saturation":
        shape["inference-gw.rps"] = lambda i: _ramp(i, o, 24, 700 * mag)
        shape["gpu-pool-a.util"] = lambda i: _ramp(i, o, 24, 37)
        shape["inference-gw.replicas"] = lambda i: _ramp(i, o, 18, 16)
        shape["k8s.pending_pods"] = lambda i: _ramp(i, o + 6, 14, 12 * mag)
        shape["inference-gw.p99_ms"] = lambda i: _ramp(i, o + 8, 16, 1000 * mag)
        shape["inference-gw.error_rate"] = lambda i: _ramp(i, o + 10, 14, 1.6 * mag)
        event(o + 14, "inference-gw", "info", "HPA inference-gw at maxReplicas (40/40)")
        if seed % 2 == 0:
            event(o - 42, "inference-gw", "deploy", "ArgoCD sync inference-gw to revision 91c0d2e (model-server 2.8.3)")
        alarm_tag, alarm_text = "inference-gw.p99_ms", "Latency SLO page: inference-gw p99 above 800 ms"
    elif scenario == "dependency-failure":
        shape["rpc-eth.block_lag"] = lambda i: _ramp(i, o, 6, 45 * mag)
        shape["rpc-eth.peers"] = lambda i: _step(i, o, -38 * mag)
        shape["rpc-proxy.error_rate"] = lambda i: _step(i, o, 5.5 * mag)
        event(o - 1, "rpc-provider", "provider_status", "Primary RPC provider status page: degraded, elevated 5xx and stale blocks")
        alarm_tag, alarm_text = "rpc-proxy.error_rate", "Burn-rate page: rpc-proxy error budget burning"
    elif scenario == "noisy-alert":
        spike = rng.uniform(2.5, 3.5)
        shape["inference-gw.error_rate"] = lambda i: _step(i, o, spike, o + 2)
        event(o - 20, "build-pipeline", "info", "Nightly certificate rotation job completed")
        alarm_tag, alarm_text, consec = "inference-gw.error_rate", "Burn-rate page: inference-gw 5-minute window over 14.4x", 1
    elif scenario == "config-drift":
        event(o - 2, "inference-gw", "manual_change",
              "kubectl edit hpa inference-gw: maxReplicas 40 to 12 (service account, no change ticket)")
        shape["inference-gw.replicas"] = lambda i: _step(i, o, -12)
        shape["inference-gw.p99_ms"] = lambda i: _ramp(i, o, 18, 900 * mag)
        shape["inference-gw.error_rate"] = lambda i: _ramp(i, o + 4, 16, 0.4 * mag)
        event(o + 5, "inference-gw", "drift_detected", "ArgoCD: inference-gw OutOfSync (live hpa.maxReplicas=12, git=40)")
        alarm_tag, alarm_text = "inference-gw.p99_ms", "Latency SLO page: inference-gw p99 above 800 ms"
    else:
        m0, m1 = o - 3, o + 19
        event(m0, "gpu-pool-a", "maintenance", f"Change CHG-{1400 + seed} approved: drain one GPU node for a driver update, traffic rerouted",
              window=[m0, m1])
        shape["gpu-pool-a.nodes_ready"] = lambda i: _step(i, m0 + 1, -1, m1)
        shape["k8s.pending_pods"] = lambda i: _step(i, m0 + 1, 3, m1)
        shape["gpu-pool-a.util"] = lambda i: _step(i, m0 + 1, 5, m1)
        alarm_tag, alarm_text, consec = "gpu-pool-a.nodes_ready", "Node alert: GPU node NotReady in gpu-pool-a", 1

    if scenario != "noisy-alert" and seed % 2 == 1:
        b = rng.randint(55, 80)
        shape["gpu-pool-a.temp_c"] = lambda i: _step(i, b, 9, b + 1)
    if scenario in ("gpu-saturation", "config-drift", "dependency-failure") and seed % 3 == 0:
        event(o - 4, "build-pipeline", "deploy", "ArgoCD sync docs-site to revision 5be10aa")
    if scenario == "bad-deploy" and seed % 2 == 0:
        event(o - 3, "build-pipeline", "deploy", "ArgoCD sync docs-site to revision 77ce9d1")

    tags = {}
    for tid, sp in specs.items():
        fn = shape.get(tid)
        series = []
        for i in range(N):
            v = sp["nom"] + (fn(i) if fn else 0.0) + rng.gauss(0, sp["noise"])
            v = round(v) if sp["int"] else round(min(max(v, 0.0), 100.0 if sp["unit"] == "%" else v), 3)
            series.append(v)
        tags[tid] = {**sp, "series": series}

    at = _alarm_time(tags[alarm_tag]["series"], specs[alarm_tag], consec, BASE)
    at = at if at is not None else o + 4
    ev.sort(key=lambda e: e["t"])
    for n, e in enumerate(ev):
        e["n"] = n + 1
    return {"id": scenario, "seed": seed, "title": title, "n": N, "now": N - 1, "now_time": hhmm(N - 1),
            "alarm": {"tag": alarm_tag, "t": at, "time": hhmm(at), "text": alarm_text,
                      "value": tags[alarm_tag]["series"][at]},
            "services": SERVICES, "tags": tags, "events": ev}


def catalog() -> list[dict]:
    out = []
    for k, (title, _truth, guided) in SCENARIOS.items():
        inc = build(k, 0)
        out.append({"id": k, "title": title, "guided": guided, "alarm": inc["alarm"]["text"], "alarm_time": inc["alarm"]["time"]})
    return out
