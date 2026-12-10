"""The eight things a tenant gets, each with the code that would create it. Nothing is applied to a real cloud."""

from __future__ import annotations

from .intake import Spec

HOURS_BY_TICKET = 11 * 24


def steps(s: Spec) -> list[dict]:
    name = f"{s.team}-{s.environment}"
    tags = f'{{ owner = "{s.owner}", team = "{s.team}", env = "{s.environment}", cost_center = "cc-{s.team}" }}'
    model_route = "in-tenant model only" if s.handles_phi else "small model first, large model on low confidence"
    rows = [
        ("Subscription and landing zone", 9, "tf",
         f'module "landing_zone" {{\n  source           = "./modules/landing-zone"\n  name             = "{name}"\n'
         f'  management_group = "{"regulated" if s.handles_phi else "standard"}"\n  location         = "{s.region}"\n'
         f"  tags             = {tags}\n}}"),
        ("Budget and cost alerts", 1, "tf",
         f'resource "azurerm_consumption_budget_subscription" "tenant" {{\n  name       = "{name}-monthly"\n'
         f"  amount     = {s.cloud_budget}\n  time_grain = \"Monthly\"\n"
         f'  notification {{ threshold = 80, operator = "GreaterThan", contact_emails = ["{s.owner}"] }}\n}}'),
        ("AKS namespace, quota, default-deny network", 2, "yaml",
         f"apiVersion: v1\nkind: Namespace\nmetadata:\n  name: {name}\n  labels: {{owner-team: {s.team}}}\n---\n"
         f"apiVersion: v1\nkind: ResourceQuota\nmetadata: {{name: quota, namespace: {name}}}\n"
         f'spec:\n  hard: {{requests.cpu: "{s.cpu}", requests.memory: {s.cpu * 4}Gi}}\n---\n'
         f"apiVersion: networking.k8s.io/v1\nkind: NetworkPolicy\nmetadata: {{name: default-deny, namespace: {name}}}\n"
         "spec: {podSelector: {}, policyTypes: [Ingress, Egress]}"),
        ("Identity groups and least-privilege roles", 2, "tf",
         f'resource "azuread_group" "dev" {{\n  display_name     = "{name}-developers"\n  security_enabled = true\n}}\n'
         'resource "azurerm_role_assignment" "dev" {\n  role_definition_name = "Azure Kubernetes Service RBAC Writer"\n'
         f'  scope                = "${{module.aks.id}}/namespaces/{name}"\n'
         "  principal_id         = azuread_group.dev.object_id\n}\n# access review: every 90 days, reviewer = tenant owner"),
        ("Repository from the golden-path template", 1, "tf",
         f'resource "github_repository" "svc" {{\n  name       = "{s.team}-service"\n  visibility = "internal"\n'
         '  template { owner = "platform", repository = "golden-service" }\n}'),
        ("AI gateway workspace with token budget", 1, "yaml",
         f"workspace: {name}\nmonthly_token_budget: {s.token_budget}000000\nalert_at: 80%\non_exhausted: downgrade_model\n"
         f"routing: {model_route}\ncache: enabled\nattribute_to: cc-{s.team}"),
        ("Dashboards, alerts and log retention", 2, "yaml",
         f"tenant: {name}\ndashboards: [golden-signals, cost, token-usage]\nalerts: [error-rate, latency-p95, budget-80]\n"
         f"log_retention_days: {365 if s.handles_phi else 90}\non_call: {s.owner}"),
        ("Starter deploy (proves the path works)", 12, "yaml",
         f"pipeline: golden-deploy\nrepo: {s.team}-service\ntarget: {name}\ngates: [tests, image-scan, policy-check]\n"
         "smoke: GET /health == 200"),
    ]
    return [{"title": t, "minutes": m, "kind": k, "code": c} for t, m, k, c in rows]
