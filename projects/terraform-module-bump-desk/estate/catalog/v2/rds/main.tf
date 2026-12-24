variable "name" { type = string }
variable "subnet_ids" { type = list(string) }
variable "kms_key_arn" {
  type    = string
  default = null
}
variable "storage_encrypted" {
  type    = bool
  default = true
}
variable "deletion_protection" {
  type    = bool
  default = false
}

module "postgres" {
  source              = "./postgres"
  name                = var.name
  subnet_ids          = var.subnet_ids
  kms_key_arn         = var.kms_key_arn
  encrypted           = var.storage_encrypted
  deletion_protection = var.deletion_protection
}

output "endpoint" { value = module.postgres.endpoint }
