---
id: node-saturation
title: Kubernetes node saturation
cause: saturation
dimension: k8s_node
action: cordon_node
ratio_min: 2.5
explain_min: 0.5
node_cpu_percent: 85
pod_restarts_per_hour: 3
---
## Symptoms
p95 latency climbs for requests that run on one k8s_node while the same pods on other nodes are fine. Slow requests concentrate on one node across several services. Kubernetes thresholds: node cpu above 85 percent or more than 3 pod restarts an hour on the node.

## Mitigation
Cordon the node so no new pods land on it, then drain it and let the scheduler move the pods. Cordoning is a mutating action and needs approval. Check pod requests and limits and the horizontal pod autoscaler afterwards.

## Verify
p95 for the service returns to baseline and no slow request carries the cordoned k8s_node.
