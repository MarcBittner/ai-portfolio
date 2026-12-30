"""Discovery answers to sizing, open questions, risks and manifests. Planning figures are made up."""
from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MODELS = {"8b": 8, "14b": 14, "32b": 32, "70b": 70}  # billions of parameters
BYTES = {"fp16": 2.0, "int8": 1.0, "int4": 0.5}
GPUS = {"l40s-48": 48, "a100-80": 80, "h100-80": 80}
OVERHEAD = 1.3  # weights plus working memory for requests
USABLE = 0.9
REGISTRY = "registry.internal.example"

SAMPLE = {
    "customer": "Northfield Reserve Bank",
    "network": "air-gapped",
    "users": 2500,
    "peak_percent": 8,
    "requests_per_minute": 1.0,
    "answer_tokens": 400,
    "model": "32b",
    "precision": "int8",
    "gpu": "a100-80",
    "gpus_per_node": 4,
    "tokens_per_gpu": 900,
    "identity": "saml",
    "documents_gb": 200,
    "ha": True,
}


class Discovery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer: str = Field(default="", max_length=60)
    network: Literal["air-gapped", "restricted", "connected", "unknown"] = "unknown"
    users: int | None = Field(default=None, ge=1, le=200_000)
    peak_percent: float | None = Field(default=None, gt=0, le=100)
    requests_per_minute: float | None = Field(default=None, gt=0, le=60)
    answer_tokens: int | None = Field(default=None, ge=1, le=8000)
    model: Literal["8b", "14b", "32b", "70b"] = "32b"
    precision: Literal["fp16", "int8", "int4"] = "int8"
    gpu: Literal["l40s-48", "a100-80", "h100-80"] = "a100-80"
    gpus_per_node: int = Field(default=4, ge=1, le=8)
    tokens_per_gpu: float = Field(default=900, gt=0, le=100_000)
    identity: Literal["oidc", "saml", "ldap", "none", "unknown"] = "unknown"
    documents_gb: float | None = Field(default=None, ge=0, le=100_000)
    ha: bool = True


ASK = {
    "users": "How many people will have access?",
    "peak_percent": "What share of them is active in the busiest hour?",
    "requests_per_minute": "How many questions a minute does an active person send?",
    "answer_tokens": "How long is a typical answer, in tokens?",
    "documents_gb": "How many gigabytes of documents must answers draw on?",
}


def questions(d: Discovery) -> list[str]:
    asked = [text for key, text in ASK.items() if getattr(d, key) is None]
    if d.network == "unknown":
        asked.append("May the cluster reach any outside network, even for updates?")
    if d.identity in ("unknown", "none"):
        asked.append("How do staff sign in today: OIDC, SAML or a directory only?")
    return asked


def sizing(d: Discovery, risks: list[str]) -> dict | None:
    needed = (d.users, d.peak_percent, d.requests_per_minute, d.answer_tokens)
    if any(v is None for v in needed):
        return None
    memory = MODELS[d.model] * BYTES[d.precision] * OVERHEAD
    per_replica = math.ceil(memory / (GPUS[d.gpu] * USABLE))
    if per_replica > d.gpus_per_node:
        risks.append(
            f"The model needs {per_replica} GPUs and does not fit on one node of {d.gpus_per_node}. "
            "Choose a smaller model, lower precision or a larger node."
        )
        return None
    active = d.users * d.peak_percent / 100
    demand = active * d.requests_per_minute / 60 * d.answer_tokens
    serving = max(1, math.ceil(demand / (per_replica * d.tokens_per_gpu)))
    replicas = serving + (1 if d.ha else 0)
    per_node = d.gpus_per_node // per_replica
    nodes = max(math.ceil(replicas / per_node), 2 if d.ha else 1)
    weights = MODELS[d.model] * BYTES[d.precision]
    docs = d.documents_gb or 0
    storage = math.ceil(weights * 3 + docs * 3 + 500)
    return {
        "memory_gb": round(memory, 1),
        "gpus_per_replica": per_replica,
        "active_users": math.ceil(active),
        "demand_tokens_per_second": round(demand),
        "replicas": replicas,
        "gpus": replicas * per_replica,
        "gpu_nodes": nodes,
        "control_plane_nodes": 3 if d.ha else 1,
        "storage_gb": storage,
        "working": [
            f"Memory: {MODELS[d.model]}B parameters at {d.precision} ({BYTES[d.precision]:g} GB a billion) x {OVERHEAD} = {memory:.1f} GB, "
            f"{per_replica} x {GPUS[d.gpu]} GB GPU per replica",
            f"Demand: {active:g} active x {d.requests_per_minute:g} a minute / 60 x {d.answer_tokens} tokens "
            f"= {demand:.0f} tokens a second",
            f"Replicas: {serving} to serve it" + (" + 1 spare" if d.ha else ", no spare"),
            f"Storage: model x 3 versions + {docs:g} GB documents x 3 copies + 500 GB logs = {storage} GB",
        ],
    }


def risk_list(d: Discovery) -> list[str]:
    risks = []
    if d.network == "air-gapped":
        risks.append("No outside network: mirror every image, chart, model file and driver before the visit.")
    if d.identity == "saml":
        risks.append("SAML only: put an OIDC broker in front, and test group claims in the proof of concept.")
    if d.identity == "ldap":
        risks.append("Directory only: connect an OIDC broker to it, and agree who owns the service account.")
    if d.identity == "none":
        risks.append("No sign-in system named: the platform must not go live without one.")
    if not d.ha:
        risks.append("No spare replica: a node failure or an upgrade stops the service.")
    return risks


def manifests(d: Discovery, s: dict) -> str:
    name = re.sub(r"[^a-z0-9]+", "-", d.customer.split("\n")[0].lower()).strip("-")[:30] or "customer"
    ns = f"ai-{name}".rstrip("-")
    spread = "DoNotSchedule" if d.ha else "ScheduleAnyway"
    return f"""apiVersion: v1
kind: Namespace
metadata:
  name: {ns}
  labels:
    pod-security.kubernetes.io/enforce: restricted
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-quota
  namespace: {ns}
spec:
  hard:
    requests.nvidia.com/gpu: "{s['gpus'] + s['gpus_per_replica']}"
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inside-only
  namespace: {ns}
spec:
  podSelector: {{}}
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - podSelector: {{}}
        - namespaceSelector:
            matchLabels: {{kubernetes.io/metadata.name: ingress}}
  egress:
    - to:
        - podSelector: {{}}
    - to:
        - namespaceSelector:
            matchLabels: {{kubernetes.io/metadata.name: kube-system}}
      ports:
        - {{protocol: UDP, port: 53}}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: model-server
  namespace: {ns}
spec:
  replicas: {s['replicas']}
  strategy:
    rollingUpdate: {{maxSurge: 1, maxUnavailable: 0}}
  selector:
    matchLabels: {{app: model-server}}
  template:
    metadata:
      labels: {{app: model-server}}
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: {spread}
          labelSelector:
            matchLabels: {{app: model-server}}
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile: {{type: RuntimeDefault}}
      containers:
        - name: server
          image: {REGISTRY}/ai/model-server:1.0.0
          args: ["--model", "/models/{d.model}-{d.precision}"]
          ports: [{{containerPort: 8000}}]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities: {{drop: [ALL]}}
          readinessProbe:
            httpGet: {{path: /health, port: 8000}}
          resources:
            limits:
              nvidia.com/gpu: "{s['gpus_per_replica']}"
          volumeMounts:
            - {{name: models, mountPath: /models, readOnly: true}}
      volumes:
        - name: models
          persistentVolumeClaim: {{claimName: model-store}}
"""


def checks(d: Discovery) -> list[str]:
    steps = [
        "Smoke test: POST one question to the model server's REST API and get an answer.",
        "Sign-in: a user outside the allowed group is refused.",
        "Network: from inside a pod, a request to a public address fails.",
    ]
    if d.ha:
        steps.append("Failure: drain one GPU node while asking questions; answers keep coming.")
    steps.append("Load: hold the busiest-hour token rate for 30 minutes and record the slowest answers.")
    return steps


def summary(d: Discovery, s: dict | None, asked: list[str], risks: list[str]) -> str:
    who = d.customer.split("\n")[0] or "The customer"
    lines = [f"{who}: {d.network} deployment."]
    if s:
        lines.append(
            f"Starting size: {s['gpus']} GPUs ({d.gpu}) on {s['gpu_nodes']} nodes, "
            f"{s['replicas']} model replicas, {s['storage_gb']} GB storage. "
            "To be confirmed by a load test on the real hardware."
        )
    else:
        lines.append("No size yet: see the open items.")
    lines += [f"Open: {q}" for q in asked] + [f"Note: {r}" for r in risks]
    return "\n".join(lines)


def plan(d: Discovery) -> dict:
    risks = risk_list(d)
    asked = questions(d)
    s = sizing(d, risks)
    ready = s and d.network != "unknown"
    return {
        "sizing": s,
        "questions": asked,
        "risks": risks,
        "manifests": manifests(d, s) if ready else None,
        "checks": checks(d),
        "summary": summary(d, s, asked, risks),
    }
