variable "districts" {
  description = "District ids; each gets its own student-records bucket."
  type        = set(string)
}

variable "vpc_cidr" {
  type = string
}

variable "prompt_log_retention_days" {
  description = "Retention for assistant prompt logs. 0 (never expire) is rejected."
  type        = number
  default     = 30

  validation {
    condition     = var.prompt_log_retention_days > 0 && var.prompt_log_retention_days <= 30
    error_message = "Prompt logs must expire within 30 days."
  }
}

variable "injection_guardrail" {
  description = "Mode of the guardrail on student-written text. Only block is accepted."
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
