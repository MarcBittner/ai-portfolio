variable "vpc_id" {
  type = string
}

variable "public_subnet_ids" {
  type = list(string)
}

variable "blue_weight" {
  type    = number
  default = 100
}

variable "container_image" {
  type = string
}

variable "tags" {
  type = map(string)
}

resource "aws_lb" "api" {
  name               = "imaging-api"
  load_balancer_type = "application"
  subnets            = var.public_subnet_ids

  access_logs {
    bucket  = "imaging-alb-logs-prod"
    enabled = true
  }

  tags = var.tags
}

resource "aws_lb_target_group" "blue" {
  name     = "imaging-api-blue"
  port     = 443
  protocol = "HTTPS"
  vpc_id   = var.vpc_id
  tags     = var.tags
}

resource "aws_lb_target_group" "green" {
  name     = "imaging-api-green"
  port     = 443
  protocol = "HTTPS"
  vpc_id   = var.vpc_id
  tags     = var.tags
}

resource "aws_lb_listener_rule" "blue" {
  listener_arn = "arn:aws:elasticloadbalancing:us-east-1:111122223333:listener/app/imaging-api/example"
  priority     = 10

  action {
    type = "forward"

    forward {
      target_group {
        arn    = aws_lb_target_group.blue.arn
        weight = var.blue_weight
      }

      target_group {
        arn    = aws_lb_target_group.green.arn
        weight = 100 - var.blue_weight
      }
    }
  }

  tags = var.tags
}

output "dns_name" {
  value = aws_lb.api.dns_name
}

output "blue_weight" {
  value = var.blue_weight
}
