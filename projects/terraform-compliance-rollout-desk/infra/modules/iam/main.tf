variable "oidc_provider" {
  type = string
}

variable "deploy_role_arn" {
  type = string
}

variable "tags" {
  type = map(string)
}

resource "aws_iam_role" "deployer" {
  name               = "imaging-deployer"
  assume_role_policy = <<-EOT
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Principal": {"Federated": "${var.oidc_provider}"},
          "Action": "sts:AssumeRoleWithWebIdentity"
        }
      ]
    }
  EOT
  tags = var.tags
}

resource "aws_iam_role_policy" "deployer" {
  name = "imaging-deployer-scoped"
  role = aws_iam_role.deployer.id
  policy = <<-EOT
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": ["eks:DescribeCluster", "eks:ListClusters"],
          "Resource": "arn:aws:eks:us-east-1:111122223333:cluster/imaging-prod"
        },
        {
          "Effect": "Allow",
          "Action": ["ecr:GetAuthorizationToken", "ecr:BatchGetImage"],
          "Resource": "arn:aws:ecr:us-east-1:111122223333:repository/imaging-api"
        }
      ]
    }
  EOT
}
