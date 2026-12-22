variable "region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  type    = string
  default = "device-lookup"
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "client_security_group_ids" {
  type = list(string)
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
}

variable "replicas_per_shard" {
  type    = number
  default = 1
}

variable "automatic_failover_enabled" {
  type    = bool
  default = true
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
  type    = string
  default = null
}

variable "review_auth" {
  type    = string
  default = "iam"
}

variable "review_password" {
  type      = string
  default   = null
  sensitive = true
  ephemeral = true
}
