variable "project" {
  type    = string
  default = "claims-preview"
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "access_token" {
  type      = string
  default   = "offline-plan-only"
  sensitive = true
}

variable "env_name" {
  type = string
}

variable "services" {
  type = list(string)
}

variable "image_tag" {
  type = string
}

variable "public_access" {
  type    = bool
  default = false
}

variable "data_mode" {
  type    = string
  default = "synthetic"
  validation {
    condition     = contains(["synthetic", "production_copy"], var.data_mode)
    error_message = "data_mode is synthetic or production_copy."
  }
}

variable "ttl_hours" {
  type    = number
  default = 72
}

variable "max_instances" {
  type    = number
  default = 2
}
