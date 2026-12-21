variable "vpc_id" {
  type        = string
  description = "VPC that hosts the imaging API and its data stores"
}

variable "private_subnet_ids" {
  type        = list(string)
  description = "Private subnets for the EKS managed node group"
}

variable "public_subnet_ids" {
  type        = list(string)
  description = "Public subnets for the blue-green load balancer"
}

variable "deploy_role_arn" {
  type        = string
  description = "Deployment role assumed by CI through OIDC"
}

variable "container_image" {
  type        = string
  description = "Signed image for the green target group"
}
