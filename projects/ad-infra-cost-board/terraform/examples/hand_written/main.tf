# Written by hand, without the module, so the board has something to catch.
provider "aws" {
  region                      = "us-east-1"
  access_key                  = "offline"
  secret_key                  = "offline"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

resource "aws_launch_template" "frequency_capper" {
  name_prefix   = "frequency-capper-"
  image_id      = "ami-00000000000000000"
  instance_type = "m4.4xlarge"

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size = 500
      volume_type = "gp2"
    }
  }

  tag_specifications {
    resource_type = "instance"
    tags          = { service = "frequency-capper", env = "prod" }
  }
}

resource "aws_autoscaling_group" "frequency_capper" {
  name_prefix        = "frequency-capper-"
  min_size           = 2
  max_size           = 4
  availability_zones = ["us-east-1a"]

  launch_template {
    id      = aws_launch_template.frequency_capper.id
    version = "$Latest"
  }

  tag {
    key                 = "env"
    value               = "prod"
    propagate_at_launch = true
  }
}
