"""Synthetic sample repo for a ten-person startup running on three clouds."""

AWS = '''resource "aws_security_group" "bastion" {
  name = "bastion"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_s3_bucket" "uploads" {
  bucket = "acme-customer-uploads"
  acl    = "public-read"
}

resource "aws_iam_role_policy" "worker" {
  name   = "worker"
  role   = "worker"
  policy = <<EOT
{
  "Statement": [{
    "Effect": "Allow",
    "Action": "*",
    "Resource": "*"
  }]
}
EOT
}

resource "aws_instance" "staging_api" {
  ami           = "ami-0abc"
  instance_type = "m5.4xlarge"
  tags = {
    Environment = "staging"
  }
}

resource "aws_db_instance" "main" {
  identifier              = "main"
  instance_class          = "db.m5.large"
  backup_retention_period = 0
  multi_az                = false
  tags = {
    Environment = "prod"
    CostCenter  = "platform"
  }
}
'''

GCP = '''resource "google_compute_firewall" "ssh" {
  name          = "allow-ssh"
  network       = "default"
  source_ranges = ["0.0.0.0/0"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
'''

AZURE = '''resource "azurerm_storage_account" "exports" {
  name                            = "acmeexports"
  allow_nested_items_to_be_public = true
  enable_https_traffic_only       = true
}
'''

CI = '''name: ci
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - run: npm ci && npm test
      - uses: aquasecurity/trivy-action@master
      - run: echo "deploying with ${{ secrets.DEPLOY_TOKEN }}"
'''

PREVIEW = '''name: pr-preview
on: pull_request_target
permissions:
  contents: read
jobs:
  preview:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: ./scripts/preview.sh
'''

DOCKER = '''FROM node:latest
ARG NPM_TOKEN
WORKDIR /app
COPY . .
RUN curl -fsSL https://get.example.dev/install.sh | sh
RUN npm ci --omit=dev
CMD ["node", "server.js"]
'''

K8S = '''apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  labels:
    environment: prod
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/acme/api:1.14.2
          securityContext:
            privileged: true
          ports:
            - containerPort: 8080
'''

SAMPLE: dict[str, str] = {
    "infra/aws/main.tf": AWS, "infra/gcp/main.tf": GCP, "infra/azure/main.tf": AZURE,
    ".github/workflows/ci.yml": CI, ".github/workflows/pr-preview.yml": PREVIEW,
    "Dockerfile": DOCKER, "deploy/api.yaml": K8S,
}

CLEAN: dict[str, str] = {
    "Dockerfile": "FROM python:3.12-slim\nCOPY . /app\nUSER 10001\nCMD [\"python\", \"/app/main.py\"]\n",
}
