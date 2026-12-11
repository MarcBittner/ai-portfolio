import type { Agent } from "./cluster.ts";
import type { Plan } from "./policy.ts";

export function manifests(agent: Agent, plan: Plan): string {
  const ns = `tenant-${plan.tenant}`;
  return `apiVersion: v1
kind: ResourceQuota
metadata: { name: agents, namespace: ${ns} }
spec:
  hard: { pods: "${plan.maxAgents}", limits.memory: ${plan.maxAgents * 512}Mi }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: ${agent.id}, namespace: ${ns} }
spec:
  replicas: ${agent.state === "hibernated" ? 0 : 1}
  selector: { matchLabels: { agent: ${agent.id} } }
  template:
    metadata: { labels: { agent: ${agent.id}, tenant: ${plan.tenant} } }
    spec:
      automountServiceAccountToken: false
      securityContext: { runAsNonRoot: true, seccompProfile: { type: RuntimeDefault } }
      containers:
        - name: agent
          image: registry.example/agent-runtime:${agent.version}
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: { drop: [ALL] }
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: ${agent.id}-egress, namespace: ${ns} }
spec:
  podSelector: { matchLabels: { agent: ${agent.id} } }
  policyTypes: [Ingress, Egress]
  ingress: []
  egress:
    # pods reach only the egress proxy, which enforces: ${plan.egress.join(", ")}
    - to: [{ namespaceSelector: { matchLabels: { role: egress-proxy } } }]
      ports: [{ port: 3128 }]
`;
}
