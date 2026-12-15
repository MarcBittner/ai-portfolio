target                = "cloud"
storage_encrypted     = true
encryption_key        = "alias/engine-cloud"
rbac_roles            = ["operator", "auditor", "release-bot"]
backup_retention_days = 14
owner                 = "platform-team"
alarm_target          = "arn:aws:sns:us-east-1:000000000000:engine-alerts"
image                 = "registry.example/engine:2026.12.3"
