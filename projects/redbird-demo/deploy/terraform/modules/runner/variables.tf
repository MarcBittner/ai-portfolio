variable "target" {
  type        = string
  description = "cloud, private-vpc or on-prem"
}

variable "storage_encrypted" { type = bool }
variable "encryption_key" { type = string }
variable "rbac_roles" { type = list(string) }
variable "backup_retention_days" { type = number }
variable "owner" { type = string }
variable "alarm_target" { type = string }
variable "image" { type = string }
variable "desired_count" {
  type    = number
  default = 2
}
