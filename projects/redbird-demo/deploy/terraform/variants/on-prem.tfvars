target                = "on-prem"
storage_encrypted     = true
encryption_key        = "luks-volume-key"
rbac_roles            = ["operator", "*"]   # wildcard role copied from a lab cluster
backup_retention_days = 0
owner                 = "site-admin"
alarm_target          = ""
image                 = "registry.example/engine:2026.12.3"
