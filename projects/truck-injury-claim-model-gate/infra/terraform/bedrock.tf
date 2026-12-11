variable "role_name" {
  type = string
}

variable "model_arns" {
  type        = list(string)
  description = "Exact model or inference-profile ARNs. Wildcards are rejected."
  validation {
    condition     = length(var.model_arns) > 0 && alltrue([for a in var.model_arns : !strcontains(a, "*")])
    error_message = "List each model ARN; wildcards are not allowed."
  }
}

resource "aws_iam_role_policy" "invoke" {
  name = "invoke-listed-models"
  role = var.role_name
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = var.model_arns }]
  })
}
