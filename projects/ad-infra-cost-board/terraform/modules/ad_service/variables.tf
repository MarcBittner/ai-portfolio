variable "service" { type = string }
variable "team" { type = string }
variable "env" { type = string }
variable "instance_type" { type = string }
variable "min_size" { type = number }
variable "max_size" { type = number }
variable "zones" { type = list(string) }
variable "ami_id" {
  type    = string
  default = "ami-00000000000000000"
}
variable "volume_gb" {
  type    = number
  default = 100
}
