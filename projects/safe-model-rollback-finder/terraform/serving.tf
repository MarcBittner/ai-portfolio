terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "model_version" {
  type        = number
  description = "Registry version the scoring job loads."
}

variable "feature_code" {
  type        = string
  description = "Feature code release the scoring job runs."
}

variable "image_tag" {
  type        = string
  description = "Image the scoring job runs in."
}

resource "aws_ecr_repository" "scoring" {
  name = "readmission-scoring"
}

# The checker reads countNumber from this policy to know which images still exist.
resource "aws_ecr_lifecycle_policy" "scoring" {
  repository = aws_ecr_repository.scoring.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last ten images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 10
      }
      action = { type = "expire" }
    }]
  })
}

resource "aws_ssm_parameter" "serving" {
  name = "/readmission/serving"
  type = "String"
  value = jsonencode({
    model_version = var.model_version
    feature_code  = var.feature_code
    image_tag     = var.image_tag
  })
}
