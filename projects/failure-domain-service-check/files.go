package main

import (
	"fmt"
	"math"
	"strings"
)

func Files(s Spec, need int) []File {
	n := s.Name
	kind, api, strategy := "Deployment", "apps/v1", ""
	if s.Rollout == "canary" {
		kind, api = "Rollout", "argoproj.io/v1alpha1"
		strategy = `  strategy:
    canary:
      steps:
        - setWeight: 5
        - pause: {duration: 10m}
        - setWeight: 50
        - pause: {duration: 10m}
`
	}
	minUp := need
	if minUp >= s.Replicas {
		minUp = s.Replicas - 1
	}
	workload := fmt.Sprintf(`apiVersion: %s
kind: %s
metadata:
  name: %s
spec:
  replicas: %d
%s  selector:
    matchLabels: {app: %s}
  template:
    metadata:
      labels: {app: %s}
    spec:
      serviceAccountName: %s
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels: {app: %s}
      containers:
        - name: app
          image: registry.example/%s:IMAGE_TAG
          resources:
            requests: {cpu: 250m, memory: 256Mi}
            limits: {memory: 256Mi}
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: %s
spec:
  minAvailable: %d
  selector:
    matchLabels: {app: %s}
`, api, kind, n, s.Replicas, strategy, n, n, n, n, n, n, minUp, n)

	argo := fmt.Sprintf(`apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: %s
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example/platform/services.git
    path: services/%s/k8s
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: %s
  syncPolicy:
    automated: {prune: true, selfHeal: true}
    syncOptions: [CreateNamespace=true]
`, n, n, n)

	quoted := []string{}
	for _, p := range s.permissions() {
		quoted = append(quoted, `"`+p+`"`)
	}
	perms := "[" + strings.Join(quoted, ", ") + "]"
	id := strings.ReplaceAll(n, "-", "_")
	tf := &strings.Builder{}
	if s.Cloud == "aws" {
		fmt.Fprintf(tf, `variable "bucket_arn" { type = string }

resource "aws_iam_policy" "%s" {
  name = "%s"
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = %s, Resource = "${var.bucket_arn}/*" }]
  })
}
`, id, n, perms)
		if s.Database != "none" {
			fmt.Fprintf(tf, `
resource "aws_db_instance" "%s" {
  identifier                  = "%s"
  engine                      = "postgres"
  instance_class              = "db.t4g.medium"
  allocated_storage           = 20
  multi_az                    = %t
  storage_encrypted           = true
  deletion_protection         = true
  backup_retention_period     = 7
  username                    = "app"
  manage_master_user_password = true
  final_snapshot_identifier   = "%s-final"
}
`, id, n, s.Database == "multi", n)
		}
	} else {
		fmt.Fprintf(tf, `variable "project" { type = string }

resource "google_project_iam_custom_role" "%s" {
  project     = var.project
  role_id     = "%s"
  title       = "%s"
  permissions = %s
}
`, id, id, n, perms)
		if s.Database != "none" {
			tier := "ZONAL"
			if s.Database == "multi" {
				tier = "REGIONAL"
			}
			fmt.Fprintf(tf, `
resource "google_sql_database_instance" "%s" {
  project             = var.project
  name                = "%s"
  database_version    = "POSTGRES_16"
  deletion_protection = true
  settings {
    tier              = "db-custom-2-7680"
    availability_type = "%s"
    backup_configuration { enabled = true }
  }
}
`, id, n, tier)
		}
	}

	budget := math.Round((100-s.SLO)*1e4) / 1e6
	alerts := fmt.Sprintf(`apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: %s-slo
spec:
  groups:
    - name: %s
      rules:
        - alert: ErrorBudgetBurningFast
          expr: |
            sum(rate(http_requests_total{app="%s",code=~"5.."}[1h])) / sum(rate(http_requests_total{app="%s"}[1h])) > 14.4 * %g
            and
            sum(rate(http_requests_total{app="%s",code=~"5.."}[5m])) / sum(rate(http_requests_total{app="%s"}[5m])) > 14.4 * %g
          labels: {severity: page}
`, n, n, n, n, budget, n, n, budget)

	ci := fmt.Sprintf(`name: %s
on:
  pull_request:
    paths: ["services/%s/**"]
jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - run: terraform fmt -check
        working-directory: services/%s
      - run: terraform init -backend=false && terraform validate
        working-directory: services/%s
`, n, n, n, n)

	dir := "services/" + n + "/"
	return []File{
		{dir + "main.tf", tf.String()},
		{dir + "k8s/workload.yaml", workload},
		{dir + "k8s/alerts.yaml", alerts},
		{"apps/" + n + ".yaml", argo},
		{".github/workflows/" + n + ".yaml", ci},
	}
}
