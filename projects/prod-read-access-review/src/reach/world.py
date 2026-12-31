"""The made-up world: hospitals, tables, the one database and the AWS names in the change."""
ACCOUNT, REGION = "111122223333", "us-east-2"
INSTANCES = {"replica": "db-MADEUPREPLICA000001", "primary": "db-MADEUPPRIMARY000001"}
TENANTS = {"cedar-valley": "Cedar Valley Hospital", "harbor-point": "Harbor Point Medical",
           "north-ridge": "North Ridge Clinic"}
TABLES = {
    "messages": ["message_id", "tenant_id", "patient_id", "priority", "sent_at", "delivered_at", "body"],
    "escalations": ["escalation_id", "tenant_id", "message_id", "level", "raised_at"],
    "patients": ["patient_id", "tenant_id", "patient_name", "date_of_birth"],
    "billing_accounts": ["account_id", "tenant_id", "card_last_four"],
}
DEFAULT = {
    "messages": ["message_id", "tenant_id", "patient_id", "priority", "sent_at", "delivered_at"],
    "escalations": ["escalation_id", "tenant_id", "message_id", "level", "raised_at"],
    "patients": ["patient_id", "tenant_id"],
}
OTHER_USER = "app_service"


def user_for(tenant):
    return "pipeline_" + tenant.replace("-", "_")


def arn(instance, user):
    return f"arn:aws:rds-db:{REGION}:{ACCOUNT}:dbuser:{INSTANCES[instance]}/{user}"
