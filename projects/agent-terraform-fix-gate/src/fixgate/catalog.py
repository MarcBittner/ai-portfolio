"""What exists. A trimmed hand-written copy of the provider schemas for the resource types in this demo,
plus the roles each identity actually used. A real deployment would load `terraform providers schema -json`
and the cloud's IAM recommender."""

from __future__ import annotations

SCHEMA: dict[str, set[str]] = {
    "google_service_account": {"account_id", "display_name", "description", "project"},
    "google_project_iam_member": {"project", "role", "member", "condition"},
    "google_storage_bucket": {"name", "location", "project", "uniform_bucket_level_access", "public_access_prevention", "versioning", "encryption", "labels", "logging"},
    "google_storage_bucket_iam_member": {"bucket", "role", "member", "condition"},
    "google_container_cluster": {
        "name", "location", "project", "enable_autopilot", "network", "subnetwork", "private_cluster_config", "workload_identity_config",
        "master_authorized_networks_config", "network_policy", "binary_authorization", "deletion_protection", "release_channel",
    },
    "google_iam_workload_identity_pool": {"workload_identity_pool_id", "display_name", "project"},
    "google_iam_workload_identity_pool_provider": {"workload_identity_pool_id", "workload_identity_pool_provider_id", "attribute_mapping", "attribute_condition", "oidc", "project"},
    "google_service_account_iam_member": {"service_account_id", "role", "member", "condition"},
    "google_service_account_key": {"service_account_id", "public_key_type", "keepers"},
    "kubernetes_network_policy": {"metadata", "spec"},
    "aws_iam_role_policy": {"name", "role", "policy"},
}

NESTED: dict[str, set[str]] = {
    "private_cluster_config": {"enable_private_nodes", "enable_private_endpoint", "master_ipv4_cidr_block"},
    "workload_identity_config": {"workload_pool"},
    "binary_authorization": {"evaluation_mode"},
    "network_policy": {"enabled", "provider"},
    "versioning": {"enabled"},
    "condition": {"title", "description", "expression"},
    "oidc": {"issuer_uri", "allowed_audiences"},
}

# role -> permissions, trimmed to the ones that matter here
ROLES: dict[str, set[str]] = {
    "roles/owner": {"*"},
    "roles/editor": {"*"},
    "roles/storage.admin": {"storage.objects.get", "storage.objects.list", "storage.objects.create", "storage.objects.delete", "storage.buckets.delete", "storage.buckets.setIamPolicy"},
    "roles/storage.objectAdmin": {"storage.objects.get", "storage.objects.list", "storage.objects.create", "storage.objects.delete"},
    "roles/storage.objectViewer": {"storage.objects.get", "storage.objects.list"},
    "roles/storage.objectCreator": {"storage.objects.create"},
    "roles/pubsub.publisher": {"pubsub.topics.publish"},
    "roles/pubsub.admin": {"pubsub.topics.publish", "pubsub.topics.delete", "pubsub.topics.setIamPolicy"},
    "roles/logging.logWriter": {"logging.logEntries.create"},
    "roles/iam.workloadIdentityUser": {"iam.serviceAccounts.getAccessToken"},
    "roles/iam.serviceAccountTokenCreator": {"iam.serviceAccounts.getAccessToken", "iam.serviceAccounts.signBlob", "iam.serviceAccounts.signJwt"},
    "roles/artifactregistry.reader": {"artifactregistry.repositories.downloadArtifacts"},
}
