locals {
  arn = "${var.region}:${var.account}"

  rights = concat(
    [
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = ["arn:aws:s3:::${var.name}-uploads-${var.account}/*"] },
      # Secrets Manager ends each ARN with six random characters.
      { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = ["arn:aws:secretsmanager:${local.arn}:secret:${var.name}/app-??????"] },
    ],
    var.queue == "managed" ? [
      { Effect = "Allow", Action = ["sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage"], Resource = ["arn:aws:sqs:${local.arn}:${var.name}-jobs.fifo"] },
    ] : [],
    var.queue == "eventbridge" ? [
      { Effect = "Allow", Action = ["events:PutEvents"], Resource = ["arn:aws:events:${local.arn}:event-bus/${var.name}-jobs"] },
    ] : [],
    var.grant == "wildcard" ? [
      { Effect = "Allow", Action = ["s3:*"], Resource = ["*"] },
    ] : [],
  )
}

resource "aws_iam_role" "access_app" {
  name = "${var.name}-app"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["sts:AssumeRole", "sts:TagSession"], Principal = { Service = "pods.eks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy" "access_app" {
  name   = "${var.name}-app"
  role   = aws_iam_role.access_app.id
  policy = jsonencode({ Version = "2012-10-17", Statement = local.rights })
}

resource "aws_eks_addon" "access_agent" {
  cluster_name = aws_eks_cluster.cluster.name
  addon_name   = "eks-pod-identity-agent"
}

resource "aws_eks_pod_identity_association" "access_app" {
  cluster_name    = aws_eks_cluster.cluster.name
  namespace       = var.name
  service_account = "app"
  role_arn        = aws_iam_role.access_app.arn
}
