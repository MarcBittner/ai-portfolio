package main

import "fmt"

// Manifests shows the code that describes one environment.
func Manifests(name, size string) string {
	s := sizes[size]
	return fmt.Sprintf(`# Terraform: the parts that live in the cloud account
module "environment_%[1]s" {
  source        = "./modules/customer-environment"
  name          = "%[2]s"
  database_gb   = %[5]d
  deletion_protection      = true
  final_snapshot_on_delete = true
}

# Kubernetes: the parts that live in the cluster
apiVersion: v1
kind: Namespace
metadata: {name: %[2]s}
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: only-own-namespace, namespace: %[2]s}
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress:
    - from: [{podSelector: {}}]
    - from: [{namespaceSelector: {matchLabels: {kubernetes.io/metadata.name: ingress}}}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: api, namespace: %[2]s}
spec:
  replicas: %[3]d
  strategy: {rollingUpdate: {maxUnavailable: 0, maxSurge: 1}}
  selector: {matchLabels: {app: api}}
  template:
    metadata: {labels: {app: api}}
    spec:
      topologySpreadConstraints:
        - {maxSkew: 1, topologyKey: kubernetes.io/hostname, whenUnsatisfiable: ScheduleAnyway, labelSelector: {matchLabels: {app: api}}}
      containers:
        - name: api
          image: registry.example.com/api:current
          resources: {requests: {cpu: "%[4]d"}}
`, tfName(name), name, s.Replicas, s.CPU, s.DBGB)
}

func tfName(name string) string {
	b := []byte(name)
	for i := range b {
		if b[i] == '-' {
			b[i] = '_'
		}
	}
	return string(b)
}
