"""Intent to files: Terraform, Argo CD, Prometheus burn-rate rules, GitHub Actions.

Pure string rendering from validated values only; no model output reaches a file.
"""

from __future__ import annotations

from .burn import POLICIES
from .intent import Intent

EXISTING = ("inkwell-cards", "tilebox-photo")


def _id(slug: str) -> str:
    return slug.replace("-", "_")


def organization(brands: list[str], intent: Intent) -> str:
    out = ['terraform {', '  required_version = ">= 1.6"', '  required_providers {',
           '    aws = { source = "hashicorp/aws", version = "~> 5.0" }', '  }', '}', '',
           'provider "aws" {', f'  region = "{intent.region}"', '}', '',
           'data "aws_organizations_organization" "this" {}', '',
           'resource "aws_organizations_organizational_unit" "brands" {',
           '  name      = "brands"',
           '  parent_id = data.aws_organizations_organization.this.roots[0].id', '}', '',
           'resource "aws_organizations_policy" "guardrails" {', '  name = "brand-guardrails"',
           '  content = jsonencode({', '    Version = "2012-10-17"', '    Statement = [',
           '      { Effect = "Deny", Action = ["organizations:LeaveOrganization", "cloudtrail:StopLogging",',
           '      "cloudtrail:DeleteTrail", "s3:PutAccountPublicAccessBlock"], Resource = "*" },',
           '      { Effect   = "Deny", NotAction = ["iam:*", "sts:*", "organizations:*", "support:*", "budgets:*"],',
           '        Resource = "*",',
           f'      Condition = {{ StringNotEquals = {{ "aws:RequestedRegion" = ["{intent.region}"] }} }} }}',
           '    ]', '  })', '}', '',
           'resource "aws_organizations_policy_attachment" "guardrails" {',
           '  policy_id = aws_organizations_policy.guardrails.id',
           '  target_id = aws_organizations_organizational_unit.brands.id', '}', '']
    for brand in brands:
        out += [f'resource "aws_organizations_organizational_unit" "{_id(brand)}" {{',
                f'  name      = "{brand}"', '  parent_id = aws_organizations_organizational_unit.brands.id', '}', '']
        for env in intent.environments:
            out += [f'resource "aws_organizations_account" "{_id(brand)}_{env}" {{',
                    f'  name      = "{brand}-{env}"', f'  email     = "aws+{brand}-{env}@example.com"',
                    f'  parent_id = aws_organizations_organizational_unit.{_id(brand)}.id',
                    f'  tags      = {{ brand = "{brand}", env = "{env}" }}', '}', '']
    return "\n".join(out)


def stack(intent: Intent, env: str) -> str:
    name = f"{intent.brand}-{env}"
    nodes = 6 if env == "prod" else 2
    cap = int(intent.budget * (0.7 if env == "prod" else 0.3 / max(1, len(intent.environments) - 1)))
    return f'''terraform {{
  required_version = ">= 1.6"
  required_providers {{
    aws = {{ source = "hashicorp/aws", version = "~> 5.0" }}
  }}
}}

variable "account_id" {{
  type        = string
  description = "Account created by the organization stack"
}}

provider "aws" {{
  region = "{intent.region}"
  assume_role {{
    role_arn = "arn:aws:iam::${{var.account_id}}:role/OrganizationAccountAccessRole"
  }}
  default_tags {{
    tags = {{ brand = "{intent.brand}", env = "{env}", pci = "{str(intent.pci).lower()}" }}
  }}
}}

data "aws_availability_zones" "up" {{
  state = "available"
}}

resource "aws_vpc" "this" {{
  cidr_block           = "10.{ {"dev": 10, "staging": 20, "prod": 30}[env] }.0.0/16"
  enable_dns_hostnames = true
}}

resource "aws_subnet" "private" {{
  count             = 3
  vpc_id            = aws_vpc.this.id
  cidr_block        = cidrsubnet(aws_vpc.this.cidr_block, 4, count.index)
  availability_zone = data.aws_availability_zones.up.names[count.index]
}}

resource "aws_iam_role" "cluster" {{
  name = "{name}-cluster"
  assume_role_policy = jsonencode({{
    Version   = "2012-10-17"
    Statement = [{{ Effect = "Allow", Principal = {{ Service = "eks.amazonaws.com" }}, Action = "sts:AssumeRole" }}]
  }})
}}

resource "aws_iam_role_policy_attachment" "cluster" {{
  role       = aws_iam_role.cluster.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
}}

resource "aws_kms_key" "data" {{
  enable_key_rotation = true
}}

resource "aws_eks_cluster" "this" {{
  name                      = "{name}"
  role_arn                  = aws_iam_role.cluster.arn
  enabled_cluster_log_types = ["api", "audit", "authenticator"]
  vpc_config {{
    subnet_ids              = aws_subnet.private[*].id
    endpoint_private_access = true
    endpoint_public_access  = false
  }}
  encryption_config {{
    resources = ["secrets"]
    provider {{
      key_arn = aws_kms_key.data.arn
    }}
  }}
  depends_on = [aws_iam_role_policy_attachment.cluster]
}}

resource "aws_iam_role" "node" {{
  name = "{name}-node"
  assume_role_policy = jsonencode({{
    Version   = "2012-10-17"
    Statement = [{{ Effect = "Allow", Principal = {{ Service = "ec2.amazonaws.com" }}, Action = "sts:AssumeRole" }}]
  }})
}}

resource "aws_iam_role_policy_attachment" "node" {{
  for_each   = toset(["AmazonEKSWorkerNodePolicy", "AmazonEKS_CNI_Policy", "AmazonEC2ContainerRegistryReadOnly"])
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/${{each.value}}"
}}

resource "aws_eks_node_group" "default" {{
  cluster_name    = aws_eks_cluster.this.name
  node_group_name = "default"
  node_role_arn   = aws_iam_role.node.arn
  subnet_ids      = aws_subnet.private[*].id
  instance_types  = ["m7g.xlarge"]
  ami_type        = "AL2023_ARM_64_STANDARD"
  scaling_config {{
    desired_size = {nodes}
    min_size     = {nodes}
    max_size     = {nodes * 4}
  }}
  depends_on = [aws_iam_role_policy_attachment.node]
}}

resource "aws_s3_bucket" "uploads" {{
  bucket_prefix = "{name[:30]}-"
}}

resource "aws_s3_bucket_public_access_block" "uploads" {{
  bucket                  = aws_s3_bucket.uploads.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}}

resource "aws_s3_bucket_server_side_encryption_configuration" "uploads" {{
  bucket = aws_s3_bucket.uploads.id
  rule {{
    apply_server_side_encryption_by_default {{
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data.arn
    }}
  }}
}}

resource "aws_s3_bucket_intelligent_tiering_configuration" "uploads" {{
  bucket = aws_s3_bucket.uploads.id
  name   = "archive-cold-photos"
  tiering {{
    access_tier = "ARCHIVE_ACCESS"
    days        = 90
  }}
}}

resource "aws_budgets_budget" "monthly" {{
  name         = "{name}-monthly"
  budget_type  = "COST"
  limit_amount = "{cap}"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
}}
'''


def appset(brands: list[str], intent: Intent) -> str:
    out = []
    for env in intent.environments:
        auto = "" if env == "prod" else "\n        automated: {prune: true, selfHeal: true}"
        elements = "\n".join(f"          - brand: {b}" for b in brands)
        out.append(f'''apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: storefront-{env}
  namespace: argocd
spec:
  goTemplate: true
  generators:
    - list:
        elements:
{elements}
  template:
    metadata:
      name: "{{{{.brand}}}}-storefront-{env}"
    spec:
      project: default
      source:
        repoURL: https://github.com/example-org/storefront-deploy.git
        targetRevision: main
        path: "apps/{{{{.brand}}}}/{env}"
      destination:
        name: "{{{{.brand}}}}-{env}"
        namespace: storefront
      syncPolicy:{auto}
        syncOptions: [CreateNamespace=true]
''')
    return "---\n".join(out)


def prometheus_rules(brands: list[str], slo: float) -> str:
    budget = f"{(100 - slo) / 100:.6f}".rstrip("0")
    out = ["groups:"]
    for brand in brands:
        sel = f'brand="{brand}",route="checkout"'
        out += [f"  - name: {brand}-checkout-slo", "    rules:"]
        windows = sorted({w for p in POLICIES for w in (p.long, p.short)}, key=lambda w: w.minutes)
        for w in windows:
            out += [f"      - record: slo:checkout_error_ratio:rate{w.name}",
                    f"        expr: sum(rate(http_requests_total{{{sel},code=~\"5..\"}}[{w.name}]))"
                    f" / sum(rate(http_requests_total{{{sel}}}[{w.name}]))",
                    "        labels:", f"          brand: {brand}"]
        for p in POLICIES:
            limit = f"({p.factor} * {budget})"
            out += [f"      - alert: CheckoutBurn{p.long.name}",
                    f'        expr: slo:checkout_error_ratio:rate{p.long.name}{{brand="{brand}"}} > {limit}'
                    f' and slo:checkout_error_ratio:rate{p.short.name}{{brand="{brand}"}} > {limit}',
                    "        labels:", f"          severity: {p.severity}", f"          brand: {brand}"]
    return "\n".join(out) + "\n"


def workflow(intent: Intent) -> str:
    stacks = ", ".join(f"{intent.brand}-{e}" for e in intent.environments)
    return f'''name: landing-zone
on:
  pull_request:
  push:
    branches: [main]
permissions:
  id-token: write
  contents: read
jobs:
  plan:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        stack: [{stacks}]
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{{{ vars.PLAN_ROLE_ARN }}}}
          aws-region: {intent.region}
      - uses: hashicorp/setup-terraform@v3
      - run: terraform -chdir=stacks/${{{{ matrix.stack }}}} init
      - run: terraform -chdir=stacks/${{{{ matrix.stack }}}} fmt -check
      - run: terraform -chdir=stacks/${{{{ matrix.stack }}}} plan -out=plan.bin
  apply:
    if: github.ref == 'refs/heads/main'
    needs: plan
    runs-on: ubuntu-latest
    environment: production
    strategy:
      max-parallel: 1
      matrix:
        stack: [{stacks}]
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{{{ vars.APPLY_ROLE_ARN }}}}
          aws-region: {intent.region}
      - uses: hashicorp/setup-terraform@v3
      - run: terraform -chdir=stacks/${{{{ matrix.stack }}}} init
      - run: terraform -chdir=stacks/${{{{ matrix.stack }}}} apply -auto-approve
'''


def render(intent: Intent) -> dict[str, str]:
    brands = [*EXISTING, *([intent.brand] if intent.brand not in EXISTING else [])]
    files = {"org/main.tf": organization(brands, intent)}
    for env in intent.environments:
        files[f"stacks/{intent.brand}-{env}/main.tf"] = stack(intent, env)
    files["argocd/applicationsets.yaml"] = appset(brands, intent)
    files["monitoring/checkout-burn-rules.yaml"] = prometheus_rules(brands, intent.slo)
    files[".github/workflows/landing-zone.yml"] = workflow(intent)
    return files
