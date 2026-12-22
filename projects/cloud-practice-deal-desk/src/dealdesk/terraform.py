"""Reads the subset of HCL a design review needs, and the reference modules the practice ships."""
import re

HEADER = re.compile(r'^\s*([A-Za-z_][\w-]*)((?:\s+"[^"]*")*)\s*=?\s*\{', re.MULTILINE)


def blocks(text: str) -> list[dict]:
    """Top-level blocks as {kind, labels, body}. Raises ValueError on unbalanced braces."""
    text = re.sub(r"(?m)^\s*(#|//).*$", "", text)
    if text.count("{") != text.count("}"):
        raise ValueError("Braces do not balance")
    out, pos = [], 0
    while match := HEADER.search(text, pos):
        depth, i = 1, match.end()
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append({"kind": match[1], "labels": re.findall(r'"([^"]*)"', match[2]), "body": text[match.end():i - 1]})
        pos = i
    return out


def base(client: str, module: str) -> str:
    return f'''terraform {{
  required_providers {{
    aws = {{ source = "hashicorp/aws", version = "~> 5.60" }}
  }}
  backend "s3" {{
    bucket  = "{client}-tfstate"
    key     = "{module}/terraform.tfstate"
    region  = "us-east-1"
    encrypt = true
  }}
}}

provider "aws" {{
  region = "us-east-1"
  default_tags {{
    tags = {{ owner = "platform-team", cost_center = "{client}-cloud" }}
  }}
}}
'''


DATABASE = '''
resource "aws_db_instance" "main" {
  engine                      = "postgres"
  instance_class              = "db.m6g.large"
  allocated_storage           = 100
  storage_encrypted           = true
  multi_az                    = true
  manage_master_user_password = true
}
'''

WEB_GROUP = '''
resource "aws_security_group" "web" {
  name = "web"
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
'''

CLUSTER = '''
resource "aws_eks_cluster" "main" {
  name                      = "platform"
  role_arn                  = var.cluster_role_arn
  enabled_cluster_log_types = ["api", "audit", "authenticator"]
  vpc_config {
    subnet_ids             = var.private_subnet_ids
    endpoint_public_access = false
  }
}

resource "aws_eks_node_group" "main" {
  cluster_name   = aws_eks_cluster.main.name
  node_role_arn  = var.node_role_arn
  subnet_ids     = var.private_subnet_ids
  instance_types = ["m6i.large"]
  scaling_config {
    desired_size = 3
    min_size     = 2
    max_size     = 6
  }
}
'''

PIPELINE_ROLE = '''
resource "aws_iam_policy" "deploy" {
  name = "pipeline-deploy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["eks:DescribeCluster", "ecr:PutImage"], Resource = var.deploy_arns }]
  })
}
'''

LOGS = '''
resource "aws_s3_bucket" "logs" {
  bucket = "central-logs"
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
'''

REFERENCE_PARTS = {
    "landing-zone": LOGS + DATABASE + WEB_GROUP,
    "containers": CLUSTER + WEB_GROUP,
    "iac-cicd": PIPELINE_ROLE + LOGS,
    "migration": DATABASE + WEB_GROUP,
}


def reference(offering: str, client: str) -> str:
    return base(client, offering) + REFERENCE_PARTS[offering]
