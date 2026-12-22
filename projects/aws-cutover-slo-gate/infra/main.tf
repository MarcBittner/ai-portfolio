terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "zone_id" { type = string }
variable "domain" { type = string }

variable "aws_weight" {
  type        = map(number)
  description = "Percent of each service's traffic sent to AWS. 0 is the rollback."
  validation {
    condition     = alltrue([for w in values(var.aws_weight) : contains([0, 5, 25, 50, 100], w)])
    error_message = "Weights move in the gate's steps: 0, 5, 25, 50 or 100."
  }
}

variable "aws_target" { type = map(string) }
variable "onprem_target" { type = map(string) }

resource "aws_route53_record" "aws" {
  for_each       = var.aws_weight
  zone_id        = var.zone_id
  name           = "${each.key}.${var.domain}"
  type           = "CNAME"
  ttl            = 30
  set_identifier = "aws"
  records        = [var.aws_target[each.key]]
  weighted_routing_policy { weight = each.value }
}

resource "aws_route53_record" "onprem" {
  for_each       = var.aws_weight
  zone_id        = var.zone_id
  name           = "${each.key}.${var.domain}"
  type           = "CNAME"
  ttl            = 30
  set_identifier = "onprem"
  records        = [var.onprem_target[each.key]]
  weighted_routing_policy { weight = 100 - each.value }
}
