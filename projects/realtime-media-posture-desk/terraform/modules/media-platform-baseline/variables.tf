variable "tenants" {
  description = "Tenant ids; each gets its own recordings bucket."
  type        = set(string)
}

variable "clusters" {
  description = "Media clusters by region name."
  type        = map(object({ role_arn = string, subnet_ids = list(string) }))
}

variable "vpc_cidr" {
  type = string
}

variable "corp_cidr" {
  description = "The only range allowed to reach the Kubernetes API servers."
  type        = string
}

variable "rotation_lambda_arn" {
  type = string
}

variable "provider_key_rotation_days" {
  description = "Rotation period for the shared model-provider key. 0 (never) is rejected."
  type        = number
  default     = 90

  validation {
    condition     = var.provider_key_rotation_days > 0 && var.provider_key_rotation_days <= 90
    error_message = "Rotate the provider key at least every 90 days."
  }
}

variable "transcript_retention_days" {
  description = "Retention for call transcript logs. 0 (never expire) is rejected."
  type        = number
  default     = 30

  validation {
    condition     = var.transcript_retention_days > 0 && var.transcript_retention_days <= 30
    error_message = "Transcripts must expire within 30 days."
  }
}

variable "injection_guardrail" {
  description = "Mode of the guardrail on caller speech. Only block is accepted."
  type        = string
  default     = "block"

  validation {
    condition     = var.injection_guardrail == "block"
    error_message = "Use block: detect-only still passes the text to the model."
  }
}

variable "tags" {
  type    = map(string)
  default = {}
}
