terraform {
  required_providers {
    mimir = { source = "fgouteroux/mimir" }
  }
}

# Generated from config/alerts.yaml by silentalerts.render; a test keeps it in step.
locals {
  clusters = [
    "gcp-usc1-dev-1",
    "gcp-usc1-staging-1",
    "gcp-usc1-prod-1",
    "gcp-usc1-prod-2",
    "gcp-usc1-prod-3",
    "gcp-usc1-prod-4",
    "gcp-euw4-dev-1",
    "gcp-euw4-staging-1",
    "gcp-euw4-prod-1",
    "gcp-euw4-prod-2",
    "gcp-euw4-prod-3",
    "gcp-euw4-prod-4",
    "gcp-ase1-dev-1",
    "gcp-ase1-staging-1",
    "gcp-ase1-prod-1",
    "gcp-ase1-prod-2",
    "gcp-ase1-prod-3",
    "gcp-ase1-prod-4",
    "aws-use1-dev-1",
    "aws-use1-staging-1",
    "aws-use1-prod-1",
    "aws-use1-prod-2",
    "aws-use1-prod-3",
    "aws-use1-prod-4",
    "aws-euw1-dev-1",
    "aws-euw1-staging-1",
    "aws-euw1-prod-1",
    "aws-euw1-prod-2",
    "aws-euw1-prod-3",
    "aws-euw1-prod-4",
    "aws-apse2-dev-1",
    "aws-apse2-staging-1",
    "aws-apse2-prod-1",
    "aws-apse2-prod-2",
    "aws-apse2-prod-3",
    "aws-apse2-prod-4",
  ]
  metrics = {
    PodCrashLooping     = "kube_pod_container_status_restarts_total"
    NodeDiskFilling     = "node_filesystem_avail_bytes"
    ProxyVMSaturated    = "proxy_active_connections"
    NetworkPolicyDrops  = "cilium_drop_count_total"
    DNSServfail         = "coredns_dns_responses_total"
    Ingress5xxRatio     = "nginx_ingress_controller_requests"
    CertificateExpiring = "certmanager_certificate_expiration_timestamp_seconds"
    APIServerErrors     = "apiserver_request_total"
  }
}

resource "mimir_rule_group_alerting" "platform" {
  name      = "platform"
  namespace = "platform"
  rule {
    alert  = "PodCrashLooping"
    expr   = "increase(kube_pod_container_status_restarts_total[15m]) > 3"
    for    = "10m"
    labels = { severity = "page" }
  }
  rule {
    alert  = "NodeDiskFilling"
    expr   = "node_filesystem_avail_bytes / node_filesystem_size_bytes < 0.10"
    for    = "15m"
    labels = { severity = "page" }
  }
  rule {
    alert  = "ProxyVMSaturated"
    expr   = "proxy_active_connections / proxy_max_connections > 0.85"
    for    = "5m"
    labels = { severity = "page" }
  }
  rule {
    alert  = "NetworkPolicyDrops"
    expr   = "sum by (reason) (rate(cilium_drop_count_total[5m])) > 50"
    for    = "5m"
    labels = { severity = "page" }
  }
  rule {
    alert  = "DNSServfail"
    expr   = "sum(rate(coredns_dns_responses_total{rcode=\"SERVFAIL\"}[5m])) > 1"
    for    = "5m"
    labels = { severity = "page" }
  }
  rule {
    alert  = "Ingress5xxRatio"
    expr   = "sum(rate(nginx_ingress_controller_requests{status=~\"5..\"}[5m])) / sum(rate(nginx_ingress_controller_requests[5m])) > 0.02"
    for    = "5m"
    labels = { severity = "page" }
  }
  rule {
    alert  = "CertificateExpiring"
    expr   = "certmanager_certificate_expiration_timestamp_seconds - time() < 14 * 86400"
    for    = "1h"
    labels = { severity = "ticket" }
  }
  rule {
    alert  = "APIServerErrors"
    expr   = "sum(rate(apiserver_request_total{code=~\"5..\"}[5m])) > 1"
    for    = "10m"
    labels = { severity = "page" }
  }
}

# Mimir allows 20 rules in a group by default, so each alert's guards are split by twenty clusters.
locals {
  chunks = chunklist(local.clusters, 20)
  guards = {
    for p in setproduct(keys(local.metrics), range(length(local.chunks))) :
    "${p[0]}-${p[1]}" => { alert = p[0], clusters = local.chunks[p[1]] }
  }
}

resource "mimir_rule_group_alerting" "blind" {
  for_each  = local.guards
  name      = "blind-${each.key}"
  namespace = "platform"
  dynamic "rule" {
    for_each = each.value.clusters
    content {
      alert  = "${each.value.alert}Blind"
      expr   = "absent_over_time(${local.metrics[each.value.alert]}{cluster=\"${rule.value}\"}[15m])"
      labels = { severity = "ticket", cluster = rule.value }
    }
  }
}
