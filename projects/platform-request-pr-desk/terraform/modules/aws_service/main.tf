terraform {
  required_providers {
    aws     = { source = "hashicorp/aws", version = "~> 5.0" }
    datadog = { source = "DataDog/datadog", version = "~> 3.0" }
  }
}

variable "name" {
  type = string
}
variable "cluster_arn" {
  type = string
}
variable "image" {
  type = string
}
variable "subnet_ids" {
  type = list(string)
}
variable "security_group_ids" {
  type = list(string)
}
variable "execution_role_arn" {
  type = string
}
variable "desired_count" {
  type    = number
  default = 2
}
variable "error_threshold" {
  type    = number
  default = 5
}
variable "tags" {
  type = map(string)
  validation {
    condition     = alltrue([for k in ["owner", "cost_center", "data_class", "change_id"] : contains(keys(var.tags), k)])
    error_message = "tags must include owner, cost_center, data_class and change_id."
  }
}

resource "aws_ecs_task_definition" "this" {
  family                   = var.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = var.execution_role_arn
  container_definitions    = jsonencode([{ name = var.name, image = var.image, essential = true }])
  tags                     = var.tags
}

resource "aws_ecs_service" "this" {
  name            = var.name
  cluster         = var.cluster_arn
  task_definition = aws_ecs_task_definition.this.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"
  tags            = var.tags

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = var.security_group_ids
    assign_public_ip = false
  }
}

resource "datadog_monitor" "errors" {
  name    = "${var.name} error rate"
  type    = "metric alert"
  query   = "sum(last_5m):sum:trace.http.request.errors{service:${var.name}}.as_count() > ${var.error_threshold}"
  message = "${var.name} errors are above ${var.error_threshold} in 5 minutes."
  tags    = ["service:${var.name}", "owner:${var.tags["owner"]}"]
}
