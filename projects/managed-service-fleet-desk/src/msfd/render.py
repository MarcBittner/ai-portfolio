from __future__ import annotations

from .model import COMPONENTS, PLANS


def manifests(req: dict) -> str:
    c = COMPONENTS[req["component"]]
    cpu, gb, st = PLANS[req["plan"]]
    n = req["name"]
    return f"""apiVersion: services.example/v1
kind: {c['kind']}
metadata:
  name: {n}
  namespace: {req['team']}
  labels: {{team: {req['team']}, tier: {req['env']}}}
spec:
  version: "{req['version']}"
  replicas: {req['replicas']}
  resources:
    requests: {{cpu: "{cpu}", memory: {gb}Gi}}
  storage: {{size: {st}Gi}}
  tls: {str(req['tls']).lower()}
  backups: {{enabled: {str(req['backups']).lower()}, schedule: "0 2 * * *", retentionDays: 14}}
  expose: {"public" if req['public'] else "cluster-internal"}
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {{name: {n}, namespace: {req['team']}}}
spec:
  maxUnavailable: 1
  selector: {{matchLabels: {{app: {n}}}}}
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {{name: {n}-allow-team, namespace: {req['team']}}}
spec:
  podSelector: {{matchLabels: {{app: {n}}}}}
  ingress:
  - from: [{{namespaceSelector: {{matchLabels: {{team: {req['team']}}}}}}}]
    ports: [{{port: {c['port']}}}]
"""
