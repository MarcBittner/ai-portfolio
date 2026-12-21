import random

CLUSTER = "aks-gov-platform-01"
STAGES = [
    ("pipeline.job", "gitlab-runner"),
    ("agent.plan", "agent-runtime"),
    ("gateway.chat", "llm-gateway"),
    ("tool.repo_read", "mcp-repo"),
    ("gateway.chat", "llm-gateway"),
    ("tool.merge_request", "mcp-gitlab"),
]
PIPELINES = ["build-api", "deploy-web", "scan-images", "release-notes", "terraform-plan", "e2e-tests"]
EXPORTERS = [
    {"name": "otel-collector → Managed Prometheus", "endpoint": "https://prom-gov.eastus.prometheus.monitor.azure.us"},
    {"name": "otel-collector → Managed Grafana", "endpoint": "https://grafana-gov.usgovvirginia.grafana.azure.us"},
    {"name": "otel-collector → Log Analytics", "endpoint": "https://ods.opinsights.azure.us"},
    {"name": "agent-runtime → trace backend", "endpoint": "https://otlp.eastus.monitor.azure.com"},
    {"name": "llm-gateway → metrics", "endpoint": "https://prom-gov.eastus.prometheus.monitor.azure.us"},
]
SERVICES = ["llm-gateway", "agent-runtime", "gitlab-runner", "mcp-repo", "mcp-gitlab", "ingress-nginx", "coredns", "kube-system"]
LEVELS = ["debug", "info", "warn", "error", "audit"]


def runs():
    rng = random.Random(41)
    out = []
    for i in range(24):
        pipe = PIPELINES[i % len(PIPELINES)]
        trace = f"{rng.getrandbits(64):016x}"
        ident = f"agent://{pipe}/job-{1000 + i}/{rng.getrandbits(24):06x}"
        t = 0
        spans = []
        parent = None
        for n, (name, svc) in enumerate(STAGES):
            dur = rng.randint(20, 400) if "gateway" not in name else rng.randint(300, 2400)
            sid = f"{n:02d}{rng.getrandbits(24):06x}"
            spans.append({"id": sid, "parent": parent, "name": name, "service": svc,
                          "start_ms": t, "dur_ms": dur, "identity": ident, "trace_id": trace,
                          "attrs": {}})
            if name == "gateway.chat":
                spans[-1]["attrs"] = {"model": "gpt-class-large", "tokens_in": rng.randint(400, 3000),
                                      "tokens_out": rng.randint(50, 900)}
            parent = sid
            t += dur
        if i % 6 == 4:
            k = 3
            spans[k]["parent"] = None
            spans[k]["trace_id"] = f"{rng.getrandbits(64):016x}"
            spans[k]["identity"] = None
            spans[k]["break"] = "mcp-repo did not forward traceparent or the agent identity header"
        if i % 8 == 7:
            spans[2]["attrs"]["error"] = "upstream 429, retried"
            spans[2]["dur_ms"] += 1800
        out.append({"id": f"run-{i + 1:02d}", "pipeline": pipe, "identity": ident, "trace_id": trace,
                    "ttl_s": 900, "spans": spans})
    return out


def events():
    rng = random.Random(7)
    out = []
    weights = {"llm-gateway": 22, "agent-runtime": 16, "gitlab-runner": 14, "mcp-repo": 8, "mcp-gitlab": 6,
               "ingress-nginx": 20, "coredns": 9, "kube-system": 5}
    for svc, w in weights.items():
        for _ in range(w * 10):
            lvl = rng.choices(LEVELS, [40, 38, 10, 5, 7] if svc != "coredns" else [70, 22, 5, 3, 0])[0]
            out.append({"service": svc, "level": lvl, "kb": rng.choice([1, 2, 2, 3, 6, 12])})
    return out


def nodes():
    rng = random.Random(3)
    out = []
    for i in range(1, 9):
        out.append({"node": f"aks-sys-{i:02d}", "pool": "system" if i <= 2 else "user", "ready": True,
                    "mem_pct": rng.randint(48, 74), "throttle_pct": rng.randint(2, 14), "cpu_pct": rng.randint(30, 70)})
    out[3].update(ready=False, mem_pct=0, cpu_pct=0)
    out[5].update(mem_pct=93)
    out[6].update(throttle_pct=41, cpu_pct=96)
    return out
