terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

locals {
  standards = jsondecode(file("${path.module}/../../../src/adcost/standards.json"))
  tags      = { team = var.team, service = var.service, env = var.env }
}

resource "aws_launch_template" "this" {
  name_prefix   = "${var.service}-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size = var.volume_gb
      volume_type = local.standards.volume_type
      encrypted   = true
    }
  }

  tag_specifications {
    resource_type = "instance"
    tags          = local.tags
  }
  tag_specifications {
    resource_type = "volume"
    tags          = local.tags
  }
  tags = local.tags

  lifecycle {
    precondition {
      condition     = contains(local.standards.instance_families, split(".", var.instance_type)[0])
      error_message = "Instance family is not on the approved list."
    }
    precondition {
      condition     = contains(local.standards.environments, var.env)
      error_message = "Unknown environment."
    }
  }
}

resource "aws_autoscaling_group" "this" {
  name_prefix        = "${var.service}-"
  min_size           = var.min_size
  max_size           = var.max_size
  availability_zones = var.zones

  launch_template {
    id      = aws_launch_template.this.id
    version = "$Latest"
  }

  dynamic "tag" {
    for_each = local.tags
    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = true
    }
  }

  lifecycle {
    precondition {
      condition     = var.env != "prod" || var.min_size >= local.standards.prod_min_instances
      error_message = "Production needs more instances to survive the loss of a zone."
    }
    precondition {
      condition     = var.env != "prod" || length(var.zones) >= local.standards.prod_min_zones
      error_message = "Production must span more availability zones."
    }
  }
}
