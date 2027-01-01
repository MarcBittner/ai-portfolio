variable "task_cpu" {
  default = 512 # CPU units; 1024 is one vCPU
}

variable "task_memory" {
  default = 1024 # MiB
}

variable "web_min" {
  default = 2
}

variable "web_max" {
  default = 8
}

variable "worker_min" {
  default = 2
}

variable "worker_max" {
  default = 6
}

variable "name" {
  default = "fairturn"
}

variable "region" {
  default = "us-east-1"
}

variable "oldest_job_seconds" {
  default = 5
}

variable "image" {
  type        = string
  description = "Built with: docker build --build-arg EXTRAS=aws"
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "security_group_id" {
  type = string
}

variable "target_group_arn" {
  type = string
}

variable "app_database_url_secret_arn" {
  type = string
}

variable "redis_url_secret_arn" {
  type = string
}

variable "signing_secret_arn" {
  type = string
}
