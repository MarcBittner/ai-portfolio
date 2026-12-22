"""Kubernetes and IAM files for the bank's own EKS cluster: private registry, default-deny egress, one IAM role."""

import json

from .spec import AgentSpec

ACCOUNT = "000000000000"
REGION = "us-east-1"


def bundle(spec: AgentSpec) -> dict[str, str]:
    name = spec.name
    image = f"{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com/agents/{name}:{spec.version}"
    deployment = f"""apiVersion: v1
kind: ServiceAccount
metadata:
  name: {name}
  namespace: agents
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::{ACCOUNT}:role/agent-{name}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
  namespace: agents
spec:
  replicas: 2
  selector:
    matchLabels: {{app: {name}}}
  template:
    metadata:
      labels: {{app: {name}}}
    spec:
      serviceAccountName: {name}
      securityContext: {{runAsNonRoot: true, runAsUser: 1001}}
      containers:
        - name: agent
          image: {image}
          env:
            - {{name: AGENT_MODEL, value: {spec.model}}}
            - {{name: AGENT_TOOLS, value: "{",".join(spec.tools)}"}}
            - {{name: AGENT_APPROVAL_REQUIRED, value: "{",".join(spec.approval_required)}"}}
            - {{name: AGENT_MAX_STEPS, value: "{spec.max_steps}"}}
            - {{name: LLM_GATEWAY_URL, value: http://llm-gateway.platform:8080}}
          resources:
            requests: {{cpu: 100m, memory: 256Mi}}
            limits: {{memory: 512Mi}}
          securityContext: {{allowPrivilegeEscalation: false, readOnlyRootFilesystem: true}}
"""
    network = f"""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {name}
  namespace: agents
spec:
  podSelector:
    matchLabels: {{app: {name}}}
  policyTypes: [Ingress, Egress]
  egress:
    - to:
        - namespaceSelector: {{matchLabels: {{kubernetes.io/metadata.name: platform}}}}
      ports: [{{protocol: TCP, port: 8080}}]
    - to:
        - namespaceSelector: {{matchLabels: {{kubernetes.io/metadata.name: kube-system}}}}
      ports: [{{protocol: UDP, port: 53}}]
"""
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["secretsmanager:GetSecretValue"],
                "Resource": f"arn:aws:secretsmanager:{REGION}:{ACCOUNT}:secret:agents/{name}/*",
            }
        ],
    }
    return {
        "deployment.yaml": deployment,
        "networkpolicy.yaml": network,
        "iam-policy.json": json.dumps(policy, indent=2),
    }
