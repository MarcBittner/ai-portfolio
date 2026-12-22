package main

import (
	"encoding/json"
	"fmt"
	"strings"
)

var providers = map[string][3]string{
	"aws":   {"aws", "hashicorp/aws", "~> 5.0"},
	"gcp":   {"google", "hashicorp/google", "~> 5.0"},
	"azure": {"azurerm", "hashicorp/azurerm", "~> 3.0"},
}

// platformInputs are the values each cloud account supplies, not the caller.
var platformInputs = map[string][]string{
	"aws":   {"cluster_name", "node_role_arn", "subnet_ids"},
	"gcp":   {"project", "cluster_name", "network"},
	"azure": {"kubernetes_cluster_id", "resource_group_name", "network_security_group_name"},
}

// Terraform renders the root module (main.tf.json) for one service.
func Terraform(spec Spec) []byte {
	p := providers[spec.Cloud]
	module := map[string]any{
		"source":                "./modules/" + spec.Cloud,
		"name":                  spec.Name,
		"region":                spec.Region,
		"machine_type":          sizes[spec.Size].machine(spec.Cloud),
		"node_count":            spec.Replicas,
		"backup_retention_days": spec.BackupRetentionDays,
		"allowed_cidrs":         spec.AllowedCIDRs,
	}
	variables := map[string]any{}
	for _, in := range platformInputs[spec.Cloud] {
		kind := "string"
		if in == "subnet_ids" {
			kind = "list(string)"
		}
		variables[in] = map[string]string{"type": kind}
		module[in] = "${var." + in + "}"
	}
	provider := map[string]any{}
	switch spec.Cloud {
	case "aws":
		provider["region"] = spec.Region
	case "gcp":
		provider["region"], provider["project"] = spec.Region, "${var.project}"
	case "azure":
		provider["features"] = map[string]any{}
	}
	out, _ := json.MarshalIndent(map[string]any{
		"terraform": map[string]any{"required_providers": map[string]any{p[0]: map[string]string{"source": p[1], "version": p[2]}}},
		"provider":  map[string]any{p[0]: provider},
		"variable":  variables,
		"module":    map[string]any{strings.ReplaceAll(spec.Name, "-", "_"): module},
	}, "", "  ")
	return out
}

// Kubernetes renders the workload that runs the database nodes.
func Kubernetes(spec Spec) string {
	s := sizes[spec.Size]
	return fmt.Sprintf(`apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: %[1]s
spec:
  serviceName: %[1]s
  replicas: %[2]d
  updateStrategy: {type: OnDelete}
  selector:
    matchLabels: {app: %[1]s}
  template:
    metadata:
      labels: {app: %[1]s}
    spec:
      nodeSelector: {database: %[1]s}
      tolerations:
        - {key: database, value: %[1]s, effect: NoSchedule}
      securityContext: {runAsNonRoot: true, runAsUser: 999, fsGroup: 999}
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels: {app: %[1]s}
      containers:
        - name: mariadb
          image: mariadb:11.4
          args: ["--log-bin=mariadb-bin", "--gtid-strict-mode=ON", "--rpl-semi-sync-master-enabled=ON", "--rpl-semi-sync-slave-enabled=ON"]
          env:
            - name: MARIADB_ROOT_PASSWORD
              valueFrom:
                secretKeyRef: {name: %[1]s-root, key: password}
          ports: [{containerPort: 3306}]
          resources:
            requests: {cpu: "%[3]d", memory: %[4]dGi}
            limits: {memory: %[4]dGi}
          readinessProbe:
            exec: {command: ["healthcheck.sh", "--connect", "--innodb_initialized"]}
          volumeMounts: [{name: data, mountPath: /var/lib/mysql}]
  volumeClaimTemplates:
    - metadata: {name: data}
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests: {storage: %[5]dGi}
---
apiVersion: v1
kind: Service
metadata:
  name: %[1]s
spec:
  clusterIP: None
  selector: {app: %[1]s}
  ports: [{port: 3306}]
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: %[1]s
spec:
  maxUnavailable: 1
  selector:
    matchLabels: {app: %[1]s}
`, spec.Name, spec.Replicas, s.CPU-1, s.Memory-2, spec.StorageGB)
}
