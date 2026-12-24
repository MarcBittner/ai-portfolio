terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

provider "aws" {
  region                      = "eu-west-2"
  access_key                  = var.offline ? "offline" : null
  secret_key                  = var.offline ? "offline" : null
  skip_credentials_validation = var.offline
  skip_requesting_account_id  = var.offline
  skip_metadata_api_check     = var.offline
}

locals {
  sides = {
    low   = "10.10.0.0/16"
    guard = "10.15.0.0/16"
    high  = "10.20.0.0/16"
  }
  zones = ["eu-west-2a", "eu-west-2b"]
  services = {
    ingest  = { side = "low", image = var.ingest_image, copies = 2 }
    guard   = { side = "guard", image = var.guard_image, copies = var.guard_copies }
    release = { side = "high", image = var.release_image, copies = 2 }
  }
  subnets = {
    for pair in setproduct(keys(local.sides), [0, 1]) :
    "${pair[0]}-${pair[1]}" => { side = pair[0], index = pair[1] }
  }
}

resource "aws_vpc" "side" {
  for_each   = local.sides
  cidr_block = each.value
  tags       = { Name = "xd-${each.key}", side = each.key }
}

resource "aws_subnet" "private" {
  for_each          = local.subnets
  vpc_id            = aws_vpc.side[each.value.side].id
  cidr_block        = cidrsubnet(local.sides[each.value.side], 8, each.value.index)
  availability_zone = local.zones[each.value.index]
  tags              = { side = each.value.side }
}

resource "aws_security_group" "service" {
  for_each = local.services
  name     = "xd-${each.key}"
  vpc_id   = aws_vpc.side[each.value.side].id
  tags     = { side = each.value.side }
}

resource "aws_vpc_peering_connection" "reporting" {
  count       = var.reporting_sync ? 1 : 0
  vpc_id      = aws_vpc.side["low"].id
  peer_vpc_id = aws_vpc.side["high"].id
  tags        = { Name = "reporting-sync" }
}

resource "aws_security_group_rule" "reporting" {
  count             = var.reporting_sync ? 1 : 0
  type              = "ingress"
  from_port         = 5432
  to_port           = 5432
  protocol          = "tcp"
  cidr_blocks       = [local.sides.low]
  security_group_id = aws_security_group.service["release"].id
}

resource "aws_ecs_cluster" "platform" {
  name = "cross-domain"
}

resource "aws_cloudwatch_log_group" "service" {
  for_each          = local.services
  name              = "/cross-domain/${each.key}"
  retention_in_days = 365
}

resource "aws_ecs_task_definition" "service" {
  for_each                 = local.services
  family                   = "xd-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  container_definitions = jsonencode([{
    name      = each.key
    image     = each.value.image
    essential = true
    logConfiguration = {
      logDriver = "awslogs"
      options   = { "awslogs-group" = "/cross-domain/${each.key}", "awslogs-region" = "eu-west-2", "awslogs-stream-prefix" = each.key }
    }
  }])
}

resource "aws_ecs_service" "service" {
  for_each        = local.services
  name            = each.key
  cluster         = aws_ecs_cluster.platform.id
  task_definition = aws_ecs_task_definition.service[each.key].arn
  desired_count   = each.value.copies
  launch_type     = "FARGATE"
  tags            = { side = each.value.side }

  network_configuration {
    subnets         = [for k, s in aws_subnet.private : s.id if startswith(k, "${each.value.side}-")]
    security_groups = [aws_security_group.service[each.key].id]
  }
}

resource "aws_appautoscaling_target" "guard" {
  service_namespace  = "ecs"
  resource_id        = "service/cross-domain/guard"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = var.guard_copies
  max_capacity       = 8
  depends_on         = [aws_ecs_service.service]
}

resource "aws_appautoscaling_policy" "guard_backlog" {
  name               = "guard-backlog"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = aws_appautoscaling_target.guard.service_namespace
  resource_id        = aws_appautoscaling_target.guard.resource_id
  scalable_dimension = aws_appautoscaling_target.guard.scalable_dimension

  target_tracking_scaling_policy_configuration {
    target_value = 50
    customized_metric_specification {
      metric_name = "ApproximateNumberOfMessagesVisible"
      namespace   = "AWS/SQS"
      statistic   = "Average"
      dimensions {
        name  = "QueueName"
        value = "xd-to-guard"
      }
    }
  }
}

resource "aws_sqs_queue" "transfer" {
  for_each                = toset(["to-guard", "to-release"])
  name                    = "xd-${each.key}"
  sqs_managed_sse_enabled = true
}

resource "aws_cloudwatch_metric_alarm" "stuck_transfers" {
  alarm_name          = "transfers-waiting-over-5-minutes"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  dimensions          = { QueueName = "xd-to-guard" }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 5
  threshold           = 300
  comparison_operator = "GreaterThanThreshold"
}

resource "aws_iam_role" "guard_task" {
  name = "xd-guard-task"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy" "guard_task" {
  name = "transfer-queues"
  role = aws_iam_role.guard_task.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = var.guard_actions, Resource = var.guard_actions_resource }]
  })
}

resource "aws_db_instance" "audit" {
  identifier                  = "xd-audit"
  engine                      = "postgres"
  instance_class              = "db.t4g.medium"
  allocated_storage           = 50
  username                    = "audit"
  manage_master_user_password = true
  storage_encrypted           = true
  publicly_accessible         = false
  multi_az                    = var.db_standby
  backup_retention_period     = var.backup_days
  deletion_protection         = true
}
