variable "environment" {
  type        = string
  description = "dev, staging or production"
  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging or production."
  }
}

variable "image" {
  type        = string
  description = "Service image by digest, as built and scanned by the pipeline"
}

variable "lambda_package" {
  type        = string
  description = "Path of the zipped Lambda built by the pipeline"
}

variable "vpc_id" {
  type = string
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "target_group_arn" {
  type        = string
  description = "Target group of the internal load balancer"
}

variable "load_balancer_security_group_id" {
  type = string
}
