"""Terraform and Kubernetes files, templated from the validated spec only. Illustrative: never applied."""

from __future__ import annotations


def render(t: dict) -> dict[str, str]:
    n, p, q = t["name"], t["project"], t["quota"]
    tf_name = n.replace("-", "_")
    bindings = "".join(
        f'''resource "google_{"folder" if b["scope"] == "folder" else "project"}_iam_member" "{tf_name}_{i}" {{
  {"folder  = var.assured_folder_id" if b["scope"] == "folder" else "project = google_project.tenant.project_id"}
  role    = "{b["role"]}"
  member  = "{b["member"] if b["member"].startswith("group:") else "serviceAccount:" + b["member"] + ".gserviceaccount.com"}"
}}
''' for i, b in enumerate(t["bindings"]))
    return {
        "tenant.tf": f'''resource "google_project" "tenant" {{
  name            = "{p}"
  project_id      = "{p}"
  folder_id       = var.assured_folder_id # {t["folder"]}
  billing_account = var.billing_account
}}

resource "google_compute_shared_vpc_service_project" "tenant" {{
  host_project    = var.network_host_project
  service_project = google_project.tenant.project_id
}}

resource "google_kms_key_ring" "tenant" {{
  project  = google_project.tenant.project_id
  name     = "tenant"
  location = var.region
}}

resource "google_kms_crypto_key" "cmek" {{
  name            = "cmek"
  key_ring        = google_kms_key_ring.tenant.id
  rotation_period = "7776000s"
}}

resource "google_logging_log_view" "tenant" {{
  name   = "{n}"
  bucket = var.central_log_bucket_id
  filter = {t["log_view"]!r}
}}
''',
        "iam.tf": bindings,
        "perimeter.tf": f'''resource "google_access_context_manager_service_perimeter" "{tf_name}" {{
  parent = "accessPolicies/${{var.access_policy}}"
  name   = "accessPolicies/${{var.access_policy}}/servicePerimeters/{t["perimeter"]}"
  title  = "{t["perimeter"]}"
  status {{
    resources           = ["projects/${{google_project.tenant.number}}"]
    restricted_services = ["storage.googleapis.com", "bigquery.googleapis.com", "cloudkms.googleapis.com"]
  }}
}}
''',
        "namespace.yaml": f'''apiVersion: v1
kind: Namespace
metadata:
  name: {n}
  labels:
    pod-security.kubernetes.io/enforce: {t["pod_security"]}
---
apiVersion: v1
kind: ResourceQuota
metadata: {{name: tenant, namespace: {n}}}
spec:
  hard: {{requests.cpu: "{q["vcpu"]}", requests.memory: {q["memory_gib"]}Gi}}
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app
  namespace: {n}
  annotations:
    iam.gke.io/gcp-service-account: {t["service_account"]}.gserviceaccount.com
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {{name: same-tenant-only, namespace: {n}}}
spec:
  podSelector: {{}}
  policyTypes: [Ingress]
  ingress:
    - from: [{{podSelector: {{}}}}]
''',
    }
