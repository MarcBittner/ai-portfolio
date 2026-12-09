"""Platform guardrails. Deterministic: these decide, the model never does."""
import math
from dataclasses import replace

from kpr.platform import HEADROOM, MAX_SINGLE_REGION, MIN_REPLICAS, RPS_PER_CORE, TEAMS
from kpr.spec import Spec


def load_replicas(s: Spec) -> int:
    return math.ceil(s.peak_rps * HEADROOM / (s.cpu * RPS_PER_CORE))


def replicas(s: Spec) -> int:
    return s.replicas if s.replicas is not None else max(MIN_REPLICAS[s.availability], load_replicas(s))


def check(s: Spec) -> list[dict]:
    out = []

    def add(rule, msg, fix):
        out.append({"rule": rule, "message": msg, "fix": fix, "auto": fix is not None})

    n, team = replicas(s), TEAMS[s.team]
    if s.availability > MAX_SINGLE_REGION:
        add("slo-needs-multi-region", f"{s.availability}% is not offered in one region; the paved road tops out at {MAX_SINGLE_REGION}%.",
            {"availability": MAX_SINGLE_REGION})
    if n < MIN_REPLICAS[s.availability]:
        add("too-few-replicas", f"{s.availability}% needs at least {MIN_REPLICAS[s.availability]} replicas across zones; the request has {n}.",
            {"replicas": None})
    if n < load_replicas(s):
        add("under-capacity", f"{s.peak_rps} requests/s needs {load_replicas(s)} replicas with headroom; the request has {n}.",
            {"replicas": None})
    if s.privileged:
        add("privileged-pod", "Privileged or root containers can take over the shared node and its other tenants.", {"privileged": False})
    if s.host_path:
        add("host-mount", "Host filesystem mounts break tenant isolation.", {"host_path": False})
    if s.secrets == "env":
        add("secret-in-env", "A secret typed into an environment variable ends up in Git and in pod specs.", {"secrets": "manager"})
    if s.image_tag == "latest":
        add("mutable-image", "':latest' cannot be rolled back to a known build.", {"image_tag": "pinned"})
    if s.exposure == "public" and s.data == "sensitive":
        add("sensitive-and-public", "Sensitive data behind a public entry point needs the security review path, not self-service.",
            {"exposure": "internal"})
    need_cpu, need_gpu = n * s.cpu, n * s.gpus
    free_cpu, free_gpu = team["cpu_quota"] - team["cpu_used"], team["gpu_quota"] - team["gpu_used"]
    if need_cpu > free_cpu:
        add("cpu-quota", f"Needs {need_cpu:g} cores; team '{s.team}' has {free_cpu} free. A capacity request is a human decision.", None)
    if need_gpu > free_gpu:
        add("gpu-quota", f"Needs {need_gpu} GPUs; team '{s.team}' has {free_gpu} free. A capacity request is a human decision.", None)
    return out


def apply_defaults(s: Spec) -> Spec:
    # a fixed availability changes the replica floor, so run until stable
    for _ in range(3):
        fixes = {}
        for f in check(s):
            fixes.update(f["fix"] or {})
        new = replace(s, **fixes)
        if new == s:
            break
        s = new
    return s
