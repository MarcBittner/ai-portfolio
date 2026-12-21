variable "vpc_id" {
  type = string
}

variable "tags" {
  type = map(string)
}

resource "aws_security_group" "web" {
  name        = "imaging-web"
  description = "Public imaging API behind the load balancer"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/16"]
  }

  tags = var.tags
}

resource "aws_security_group" "admin" {
  name        = "imaging-admin"
  description = "Operator access for break-glass work"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["10.0.8.0/24"]
  }

  tags = var.tags
}

resource "aws_flow_log" "vpc" {
  vpc_id          = var.vpc_id
  traffic_type    = "ALL"
  log_destination = "arn:aws:logs:us-east-1:111122223333:log-group:/platform/vpc-flow"
  tags            = var.tags
}

output "web_sg_id" {
  value = aws_security_group.web.id
}
