variable "offline" {
  description = "Plan from nothing without an AWS account, as the demo's recorded plans are made."
  type        = bool
  default     = false
}

variable "reporting_sync" {
  type    = bool
  default = false
}

variable "guard_copies" {
  type    = number
  default = 2
}

variable "db_standby" {
  type    = bool
  default = true
}

variable "backup_days" {
  type    = number
  default = 14
}

variable "ingest_image" {
  type    = string
  default = "registry.internal.example/ingest@sha256:1f0c6a0d9a3b5f0e7c2d4b8a6e1f9c3d5b7a9e0c2f4d6b8a1c3e5f7092b4d6a8"
}

variable "guard_image" {
  type    = string
  default = "registry.internal.example/guard@sha256:7b9e2c4a6d8f0b1a3c5e7f9d2b4a6c8e0f1d3b5a7c9e2f4d6b8a0c1e3f5d7a9b"
}

variable "release_image" {
  type    = string
  default = "registry.internal.example/release@sha256:c4a1e7f3b9d5a2c8e6f0b4d1a7c3e9f5b2d8a6c0e4f1b7d3a9c5e2f8b6d0a4c1"
}

variable "guard_actions" {
  type    = list(string)
  default = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:SendMessage"]
}

variable "guard_actions_resource" {
  type    = string
  default = "arn:aws:sqs:eu-west-2:*:xd-*"
}
