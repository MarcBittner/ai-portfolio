variable "name" { type = string }
variable "reserved_concurrency" { type = number }
variable "batch_size" { type = number }
variable "function_timeout_s" { type = number }
variable "visibility_timeout_s" {
  type = number
  validation {
    condition     = var.visibility_timeout_s >= 1
    error_message = "visibility_timeout_s must be positive."
  }
}
variable "table_write_units" { type = number }
variable "max_receive_count" { type = number }
variable "function_package" { type = string }
variable "notify" { type = string }
