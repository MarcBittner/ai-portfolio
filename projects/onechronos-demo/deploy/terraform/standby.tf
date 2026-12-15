terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  type    = string
  default = "us-west-2"
}

variable "subnet_ids" {
  type        = list(string)
  description = "Private subnets reachable from the on-prem venue over Direct Connect."
}

variable "node_count" {
  type    = number
  default = 3
}

resource "aws_instance" "standby_node" {
  count         = var.node_count
  ami           = "ami-0synthetic0000000"
  instance_type = "c7i.4xlarge"
  subnet_id     = var.subnet_ids[count.index % length(var.subnet_ids)]
  tags          = { Role = "matching-standby", Index = count.index }
}

output "standby_node_ids" {
  value = aws_instance.standby_node[*].id
}
