variable "name" {
  type = string
}

variable "reader" {
  type = string
}

module "bucket" {
  source = "./bucket"
  name   = var.name
  reader = var.reader
}
