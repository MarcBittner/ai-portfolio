variable "name" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "inbound_queue_url" { type = string }
variable "outbound_queue_url" { type = string }
variable "database_endpoint" { type = string }

resource "aws_ecs_cluster" "workers" {
  name = var.name
}

resource "aws_cloudwatch_log_group" "workers" {
  name              = "/ecs/${var.name}"
  retention_in_days = 30
}

resource "aws_security_group" "workers" {
  name   = var.name
  vpc_id = var.vpc_id
}

resource "aws_iam_role" "workers" {
  name = "${var.name}-task"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "workers" {
  role       = aws_iam_role.workers.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_ecs_task_definition" "workers" {
  family                   = var.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.workers.arn
  container_definitions = jsonencode([{
    name      = "worker"
    image     = "registry.example.com/delivery-worker:4.12.0"
    essential = true
    environment = [
      { name = "DATABASE_ENDPOINT", value = var.database_endpoint },
      { name = "INBOUND_QUEUE_URL", value = var.inbound_queue_url },
      { name = "LOG_FORMAT", value = "json" },
      { name = "OUTBOUND_QUEUE_URL", value = var.outbound_queue_url },
    ]
  }])
}

resource "aws_ecs_service" "workers" {
  name            = var.name
  cluster         = aws_ecs_cluster.workers.id
  task_definition = aws_ecs_task_definition.workers.arn
  desired_count   = 6
  launch_type     = "FARGATE"
  network_configuration {
    subnets         = var.subnet_ids
    security_groups = [aws_security_group.workers.id]
  }
}
