"""Routing rules and service definitions for a plan. Written, never applied.

The slice with the most areas keeps the existing service and the default action of the listener, so undoing
a cut is deleting one listener rule.
"""

import re

MAX_VALUES = 5  # An application load balancer takes at most five condition values per rule.

HEAD = """# Written by shared-fate-finder. Never applied: read it as a proposal and run `terraform plan` first.
# Every slice runs the same image. The way back is to delete the listener rules of a slice.

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "image" { type = string }
variable "container_port" {
  type    = number
  default = 8080
}
variable "cluster_arn" { type = string }
variable "listener_arn" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "security_group_ids" { type = list(string) }
variable "execution_role_arn" { type = string }
variable "region" { type = string }
"""

SERVICE = """
# --- {title}: {areas} ---

resource "aws_lb_target_group" "{name}" {{
  name                 = "slice-{dashed}"
  port                 = var.container_port
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = var.vpc_id
  deregistration_delay = 30

  health_check {{
    path                = "/health"
    interval            = 10
    timeout             = 2
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }}
}}

resource "aws_ecs_task_definition" "{name}" {{
  family                   = "slice-{dashed}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = var.execution_role_arn

  container_definitions = jsonencode([{{
    name         = "app"
    image        = var.image
    essential    = true
    portMappings = [{{ containerPort = var.container_port }}]
    environment = [
      {{ name = "SLICE", value = "{dashed}" }},
      {{ name = "WEB_CONCURRENCY", value = "1" }},
      {{ name = "DB_POOL_SIZE", value = "{pool}" }},
      {{ name = "DB_MAX_OVERFLOW", value = "0" }},
    ]
    logConfiguration = {{
      logDriver = "awslogs"
      options = {{
        awslogs-group         = "/slices/{dashed}"
        awslogs-region        = var.region
        awslogs-stream-prefix = "app"
        awslogs-create-group  = "true"
      }}
    }}
  }}])
}}

resource "aws_ecs_service" "{name}" {{
  name            = "slice-{dashed}"
  cluster         = var.cluster_arn
  task_definition = aws_ecs_task_definition.{name}.arn
  desired_count   = {processes}
  launch_type     = "FARGATE"

  # A release starts the new copy beside the old one and goes back by itself when it is not healthy.
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  deployment_circuit_breaker {{
    enable   = true
    rollback = true
  }}

  network_configuration {{
    subnets         = var.subnet_ids
    security_groups = var.security_group_ids
  }}

  load_balancer {{
    target_group_arn = aws_lb_target_group.{name}.arn
    container_name   = "app"
    container_port   = var.container_port
  }}

  depends_on = [{rules}]
}}
"""

RULE = """
resource "aws_lb_listener_rule" "{name}" {{
  listener_arn = var.listener_arn
  priority     = {priority}

  action {{
    type             = "forward"
    target_group_arn = aws_lb_target_group.{group}.arn
  }}

  condition {{
    path_pattern {{
      values = [{values}]
    }}
  }}
}}
"""


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "root"


def render(plan: dict, paths: dict[str, list[str]], pool: int) -> str:
    slices = plan["slices"]
    if len(slices) < 2:
        return HEAD + "\n# The best plan is one service, so there is nothing to cut.\n"
    out = [HEAD]
    kept = max(slices, key=lambda s: (len(s["areas"]), "root" in s["areas"], s["requests_per_minute"]))
    if any("root" in s["areas"] for s in slices):
        kept = next(s for s in slices if "root" in s["areas"])
    out.append(f"\n# {', '.join(kept['areas'])}: stays in the existing service behind the default action of the "
               f"listener.\n# Set that service to {kept['processes']} task(s) once the slices below are healthy.\n")
    priority, names = 100, set()
    for part in slices:
        if part is kept:
            continue
        name = _slug("_".join(part["areas"]))[:24].strip("_")
        while name in names:
            name = name[:22] + f"_{len(names)}"
        names.add(name)
        values = [v for a in part["areas"] for p in paths.get(a, [f"/{a}"]) for v in (p, f"{p}/*")]
        rules = []
        for start in range(0, len(values), MAX_VALUES - 1):
            rule = name if start == 0 else f"{name}_{start // (MAX_VALUES - 1) + 1}"
            chunk = ", ".join('"' + re.sub(r'[^\w/.*?&~@:+-]', "?", v) + '"' for v in values[start:start + MAX_VALUES - 1])
            out.append(RULE.format(name=rule, group=name, priority=priority, values=chunk))
            rules.append(f"aws_lb_listener_rule.{rule}")
            priority += 1
        out.append(SERVICE.format(name=name, dashed=name.replace("_", "-"), title="Slice",
                                  areas=", ".join(part["areas"]), pool=pool, processes=part["processes"],
                                  rules=", ".join(rules)))
    return "".join(out)
