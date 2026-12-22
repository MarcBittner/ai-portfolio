variable "name" {
  type        = string
  description = "Replication group id, and the prefix for everything the module creates."
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,30}[a-z0-9]$", var.name)) && !strcontains(var.name, "--")
    error_message = "Use 2 to 32 lower-case letters, digits and single hyphens, starting with a letter."
  }
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type        = list(string)
  description = "Private subnets in at least two availability zones."
  validation {
    condition     = length(var.subnet_ids) >= 2
    error_message = "Multi-AZ needs subnets in at least two availability zones."
  }
}

variable "client_security_group_ids" {
  type        = list(string)
  description = "Security groups allowed to reach the cluster. No CIDR ingress is created."
}

variable "node_type" {
  type    = string
  default = "cache.r7g.large"
}

variable "engine_version" {
  type    = string
  default = "7.1"
}

variable "shards" {
  type    = number
  default = 3
  validation {
    condition     = var.shards >= 1 && var.shards <= 500
    error_message = "shards must be between 1 and 500."
  }
}

variable "replicas_per_shard" {
  type    = number
  default = 1
  validation {
    condition     = var.replicas_per_shard >= 0 && var.replicas_per_shard <= 5
    error_message = "replicas_per_shard must be between 0 and 5."
  }
}

variable "automatic_failover_enabled" {
  type        = bool
  default     = true
  description = "AWS requires this to be true in cluster mode. Exposed so a plan that turns it off can be reviewed."
}

variable "multi_az_enabled" {
  type    = bool
  default = true
}

variable "maxmemory_policy" {
  type    = string
  default = "volatile-lru"
}

variable "reserved_memory_percent" {
  type    = number
  default = 25
}

variable "kms_key_id" {
  type        = string
  default     = null
  description = "Customer managed key for encryption at rest. Changing it replaces the replication group."
}

variable "snapshot_retention_days" {
  type    = number
  default = 1
}

variable "apply_immediately" {
  type    = bool
  default = false
}

variable "review_auth" {
  type        = string
  default     = "password"
  description = "How the read-only review user signs in: password or iam."
  validation {
    condition     = contains(["password", "iam"], var.review_auth)
    error_message = "review_auth must be password or iam."
  }
}

variable "review_password" {
  type      = string
  default   = null
  sensitive = true
  ephemeral = true
}

variable "review_password_version" {
  type        = number
  default     = 1
  description = "Raise to rotate review_password."
}

variable "application_user_ids" {
  type        = list(string)
  default     = []
  description = "Existing ElastiCache users for the applications, added to the user group."
}

variable "alarm_actions" {
  type        = list(string)
  default     = []
  description = "SNS topic ARNs."
}

variable "max_connections_alarm" {
  type        = number
  default     = 5000
  description = "CurrConnections per node. Set it from your own client pool sizes."
}

variable "tags" {
  type    = map(string)
  default = {}
}
