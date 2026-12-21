from __future__ import annotations

SERVICES = [
    {"id": "ingest-api", "kind": "cloud-run", "stack": "Python 3.11 / FastAPI", "deployers": ["ana", "raj"], "alerts": ["ingest-5xx"], "runbook": True},
    {"id": "agent-api", "kind": "cloud-run", "stack": "Python 3.11 / FastAPI", "deployers": ["ana", "lee"], "alerts": ["agent-tool-failures"], "runbook": True},
    {"id": "etl-worker", "kind": "cloud-run", "stack": "Python 3.11 / FastAPI", "deployers": ["raj", "lee"], "alerts": ["etl-freshness"], "runbook": True},
    {"id": "console-web", "kind": "vercel", "stack": "Next.js 14 / TypeScript", "deployers": ["ana", "raj"], "alerts": [], "runbook": True},
    {"id": "field-app", "kind": "expo", "stack": "React Native / Expo", "deployers": ["lee"], "alerts": [], "runbook": False},
]

SERVICE_IDS = [s["id"] for s in SERVICES]

SPEC = [
    {"type": "google_cloud_run_v2_service", "name": "ingest-api", "attrs": {"min_instances": 1, "max_instances": 20, "memory": "512Mi", "allow_unauthenticated": False}},
    {"type": "google_cloud_run_v2_service", "name": "agent-api", "attrs": {"min_instances": 1, "max_instances": 10, "memory": "1Gi", "allow_unauthenticated": False}},
    {"type": "google_bigquery_dataset", "name": "analytics", "attrs": {"location": "US", "default_table_expiration_days": 400, "label_owner": "platform"}},
    {"type": "google_firestore_database", "name": "records", "attrs": {"database_type": "FIRESTORE_NATIVE", "location_id": "nam5", "point_in_time_recovery": "ENABLED"}},
    {"type": "google_storage_bucket", "name": "raw-landing", "attrs": {"uniform_bucket_level_access": True, "public_access_prevention": "enforced", "versioning": True, "lifecycle_delete_age_days": 90}},
    {"type": "google_discovery_engine_data_store", "name": "knowledge-search", "attrs": {"content_config": "CONTENT_REQUIRED", "solution_type": "SOLUTION_TYPE_SEARCH"}},
]

ENVIRONMENTS = {
    "prod": {"prefix": "", "scale": 1},
    "staging": {"prefix": "stg-", "scale": 0.25},
}

SCALED = {"max_instances"}
