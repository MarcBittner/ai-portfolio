variable "name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "client_cidrs" {
  type    = list(string)
  default = ["10.0.0.0/8"]
}

variable "instance_class" {
  type    = string
  default = "db.t4g.medium"
}

variable "allocated_storage" {
  type    = number
  default = 50

  validation {
    condition     = var.allocated_storage >= 20
    error_message = "The smallest volume is 20 GiB."
  }
}

variable "storage_encrypted" {
  description = "No longer read: storage is always encrypted. Kept so that callers do not break."
  type        = bool
  default     = true
}

variable "replica_zones" {
  description = "One read replica is built in each zone."
  type        = list(string)
  default     = []
}

variable "deletion_protection" {
  type    = bool
  default = false
}

variable "skip_final_snapshot" {
  type    = bool
  default = false
}
