# AWS mirror hosts, one per AWS region in fleet.json. Validated only; never applied.
terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

variable "ami_id" {
  type        = map(string)
  description = "Mirror host image per region."
}

variable "disk_gb" {
  type    = number
  default = 2000
}

locals {
  fleet   = jsondecode(file("${path.module}/../src/imagedesk/fleet.json"))
  regions = toset([for m in local.fleet.mirrors : m.region if m.cloud == "aws"])
}

resource "aws_instance" "mirror" {
  for_each      = local.regions
  region        = each.key
  ami           = var.ami_id[each.key]
  instance_type = "m7g.large"

  metadata_options {
    http_tokens = "required"
  }

  tags = {
    Name = "archive-mirror-${each.key}"
  }
}

resource "aws_ebs_volume" "archive" {
  for_each          = local.regions
  region            = each.key
  availability_zone = aws_instance.mirror[each.key].availability_zone
  size              = var.disk_gb
  type              = "gp3"
  encrypted         = true
}

resource "aws_volume_attachment" "archive" {
  for_each    = local.regions
  region      = each.key
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.archive[each.key].id
  instance_id = aws_instance.mirror[each.key].id
}
