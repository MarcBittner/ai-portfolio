"""Writes a plan back into the files a team would review, then reads them again to prove they say the same."""
from __future__ import annotations

import difflib
import re
from datetime import timedelta

import yaml

from .model import InputError, Service, World
from .plan import Change
from .read import bare, hcl2, parameter_group, read

W, T = "workloads.yaml", "platform.tf"
SPLIT = re.compile(r"^---[ \t]*\n", re.MULTILINE)


def scaled_object(s: Service, hpa: dict | None, world: World) -> dict:
    day = world.day

    def cron(minute: int) -> str:
        extra, m = divmod(minute, 1440)
        d = day + timedelta(days=extra)
        return f"{m % 60} {m // 60} {d.day} {d.month} *"

    doc: dict = {"apiVersion": "keda.sh/v1alpha1", "kind": "ScaledObject", "metadata": {"name": s.name}}
    config: dict = {}
    if hpa and hpa["kind"] == "HorizontalPodAutoscaler":
        doc["metadata"]["annotations"] = {"scaledobject.keda.sh/transfer-hpa-ownership": "true"}
        config["name"] = hpa["metadata"]["name"]
        if "namespace" in hpa["metadata"]:
            doc["metadata"]["namespace"] = hpa["metadata"]["namespace"]
        if hpa["spec"].get("behavior"):
            config["behavior"] = hpa["spec"]["behavior"]
    doc["spec"] = {"scaleTargetRef": {"name": s.name}, "minReplicaCount": s.min, "maxReplicaCount": s.max}
    if config:
        doc["spec"]["advanced"] = {"horizontalPodAutoscalerConfig": config}
    doc["spec"]["triggers"] = [
        {"type": "cpu", "metricType": "Utilization", "metadata": {"value": f"{s.target * 100:g}"}},
        *({"type": "cron", "metadata": {"timezone": world.policy.time_zone, "start": cron(f.start), "end": cron(f.end),
                                        "desiredReplicas": str(f.replicas)}} for f in s.floors)]
    return doc


def dump(doc: dict) -> str:
    return yaml.safe_dump(doc, sort_keys=False, width=120)


def _set(text: str, key: str, value) -> str:
    return re.sub(rf"(?m)^(\s*{key}:\s*)\"?\d+\"?", lambda m: f"{m[1]}{value}", text, count=1)


def edit_workloads(text: str, old: World, new: World) -> str:
    parts = SPLIT.split(text)
    docs = [yaml.safe_load(p) for p in parts]
    for s in new.services:
        was = old.service(s.name)
        if s == was:
            continue
        for i, d in enumerate(docs):
            if not d:
                continue
            if d["kind"] == "Deployment" and d["metadata"]["name"] == s.name:
                if s.pool != was.pool:
                    parts[i] = re.sub(r"(name:\s*\"?DB_POOL_SIZE\"?\s*(?:,|\n)\s*value:\s*)\"?\d+\"?",
                                      lambda m, n=s.pool: f'{m[1]}"{n}"', parts[i], count=1)
                if s.paused and not was.paused and s.scaler != "KEDA":
                    if "replicas" in d["spec"]:
                        parts[i] = _set(parts[i], "replicas", 0)
                    else:
                        parts[i] = re.sub(r"(?m)^spec:[ \t]*\n", "spec:\n  replicas: 0\n", parts[i], count=1)
        scaling = (s.min, s.max, s.floors, s.scaler) != (was.min, was.max, was.floors, was.scaler)
        at = next((i for i, d in enumerate(docs) if d and d["kind"] in ("HorizontalPodAutoscaler", "ScaledObject")
                   and d["spec"]["scaleTargetRef"]["name"] == s.name), None)
        if at is None and scaling:
            parts.append(dump(scaled_object(s, None, new)))
            docs.append(None)
        elif at is not None and s.paused and s.scaler == "KEDA":
            docs[at]["metadata"].setdefault("annotations", {})["autoscaling.keda.sh/paused-replicas"] = "0"
            parts[at] = dump(docs[at])
        elif at is not None and scaling:
            if docs[at]["kind"] == "HorizontalPodAutoscaler" and not s.floors:
                parts[at] = _set(_set(parts[at], "maxReplicas", s.max), "minReplicas", s.min)
            elif docs[at]["kind"] == "ScaledObject":
                fresh = scaled_object(s, None, new)["spec"]
                docs[at]["spec"] |= {k: fresh[k] for k in ("minReplicaCount", "maxReplicaCount", "triggers")}
                parts[at] = dump(docs[at])
            else:
                parts[at] = dump(scaled_object(s, docs[at], new))
    return "---\n".join(p if p.endswith("\n") or i == len(parts) - 1 else p + "\n" for i, p in enumerate(parts))


def _block(text: str, kind: str, label: str) -> tuple[int, int]:
    m = re.search(rf'resource\s+"{re.escape(kind)}"\s+"{re.escape(label)}"\s*{{', text)
    if not m:
        raise InputError(T, f"cannot find {kind}.{label} to edit it")
    nxt = re.search(r"(?m)^(resource|data|variable|locals|output|provider|module|terraform)\b", text[m.end():])
    return m.start(), m.end() + nxt.start() if nxt else len(text)


def edit_platform(text: str, old: World, new: World) -> str:
    tree = [r for r in hcl2.loads(text if text.endswith("\n") else text + "\n")["resource"]]

    def edit(kind: str, label: str, pattern: str, value: int) -> None:
        nonlocal text
        a, b = _block(text, kind, label)
        text = text[:a] + re.sub(pattern, lambda m: f"{m[1]}{value}", text[a:b], count=1) + text[b:]

    def resources(kind: str) -> dict:
        return {bare(k): v for r in tree for t, named in r.items() if bare(t) == kind for k, v in named.items()}

    if new.cluster.node_max != old.cluster.node_max:
        edit("aws_eks_node_group", new.cluster.name, r"(\bmax_size\s*=\s*)\d+", new.cluster.node_max)
    if new.cluster.quota != old.cluster.quota:
        label = next(k for k, v in resources("aws_servicequotas_service_quota").items()
                     if bare(v.get("quota_code")) == "L-1216C47A")
        edit("aws_servicequotas_service_quota", label, r"(\bvalue\s*=\s*)\d+", new.cluster.quota)
    for d in new.databases:
        if d.max_connections != next(x for x in old.databases if x.name == d.name).max_connections:
            ref = resources("aws_db_instance")[d.name]["parameter_group_name"]
            label, _ = parameter_group(resources("aws_db_parameter_group"), str(ref))
            edit("aws_db_parameter_group", label, r'("max_connections"\s*value\s*=\s*"?)\d+', d.max_connections)
    return text


def _same(a: World, b: World) -> bool:
    def key(w: World):
        return (w.cluster, tuple((d.name, d.max_connections) for d in w.databases),
                tuple((s.name, s.pool, True) if s.paused else
                      (s.name, s.pool, s.min, s.max, s.floors, s.target, s.rates, s.up_window) for s in w.services))
    return key(a) == key(b)


def write(files: dict[str, str], old: World, new: World) -> dict[str, str]:
    """The files with the plan in them. Refuses to hand out files that do not read back as the plan."""
    out = dict(files)
    for name, edit in ((W, edit_workloads), (T, edit_platform)):
        text = files[name].replace("\r\n", "\n")
        done = edit(text, old, new)
        out[name] = files[name] if done == text else done
    if not _same(read(out), new):
        raise InputError(W, "the plan is right, but the files are laid out in a way that cannot be edited safely")
    return out


def diff(old: dict[str, str], new: dict[str, str]) -> str:
    return "".join("".join(difflib.unified_diff(
        old[n].replace("\r\n", "\n").splitlines(True), new[n].splitlines(True), f"a/{n}", f"b/{n}", n=2))
        for n in (W, T) if old[n] != new[n])


__all__ = ["Change", "diff", "write"]
