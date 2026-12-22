variable "name" {
  type = string
}

variable "region" {
  type = string
}

variable "kubernetes_version" {
  type = string
}

variable "node_min" {
  type    = number
  default = 2
}

variable "node_max" {
  type    = number
  default = 6
}

variable "network_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "agent_namespace" {
  type    = string
  default = "agents"
}

variable "agent_service_account" {
  type    = string
  default = "agent-worker"
}
