variable "name" { type = string }
variable "port" { type = number }
variable "vpc_id" { type = string }

variable "green_weight" {
  description = "Share of traffic on the new version. The release controller moves it; 0 is the rollback."
  type        = number
  default     = 0
  validation {
    condition     = var.green_weight >= 0 && var.green_weight <= 100
    error_message = "green_weight is a percentage."
  }
}

resource "aws_lb_target_group" "colour" {
  for_each = toset(["blue", "green"])

  name        = "${var.name}-${each.key}"
  port        = var.port
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = var.vpc_id

  health_check {
    path = "/health"
  }
}

resource "aws_lb_listener_rule" "weighted" {
  listener_arn = "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/pathway/example/example"

  action {
    type = "forward"
    forward {
      target_group {
        arn    = aws_lb_target_group.colour["blue"].arn
        weight = 100 - var.green_weight
      }
      target_group {
        arn    = aws_lb_target_group.colour["green"].arn
        weight = var.green_weight
      }
    }
  }

  condition {
    path_pattern {
      values = ["/${var.name}/*"]
    }
  }

  lifecycle {
    # The controller owns the weights during a release; drift on them is expected.
    ignore_changes = [action]
  }
}

resource "aws_security_group" "tasks" {
  name        = "${var.name}-tasks"
  description = "Pods of ${var.name}"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = var.port
    to_port     = var.port
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
