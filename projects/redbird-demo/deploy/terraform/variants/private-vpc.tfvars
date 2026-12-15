target                = "private-vpc"
storage_encrypted     = true
encryption_key        = "alias/customer-managed"
rbac_roles            = ["operator", "auditor"]
backup_retention_days = 7
owner                 = ""             # the customer has not named an owner yet
alarm_target          = "arn:aws:sns:us-east-1:000000000000:customer-alerts"
image                 = "registry.example/engine:2026.12.3"
