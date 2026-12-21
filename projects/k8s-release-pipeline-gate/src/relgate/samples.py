BAD_CI = """stages: [infra, build, review, deploy]

variables:
  REGISTRY_TOKEN: glpat-9f3a7c1e5b2d8a40c6e1

plan-infra:
  stage: infra
  image: hashicorp/terraform:latest
  script:
    - terraform init
    - terraform apply -auto-approve

build-image:
  stage: build
  image: docker
  script:
    - docker build -t $CI_REGISTRY_IMAGE:latest .
    - docker push $CI_REGISTRY_IMAGE:latest

deploy-production:
  stage: deploy
  image: alpine/helm:3.15.2
  environment: production
  script:
    - helm upgrade --install web ./chart -f values.yaml
"""

GOOD_CI = """stages: [infra, build, review, deploy]

plan-infra:
  stage: infra
  image: hashicorp/terraform:1.9.5
  script:
    - terraform init
    - terraform plan -out tfplan
    - terraform apply tfplan

build-image:
  stage: build
  image: docker:27.1
  script:
    - docker build -t $CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA .
    - docker push $CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA

review-chart:
  stage: review
  image: alpine/helm:3.15.2
  script:
    - helm lint ./chart
    - helm template web ./chart -f values.yaml

deploy-staging:
  stage: deploy
  image: alpine/helm:3.15.2
  script:
    - helm upgrade --install web ./chart -f values.yaml --atomic --timeout 5m

deploy-production:
  stage: deploy
  image: alpine/helm:3.15.2
  environment: production
  when: manual
  script:
    - helm upgrade --install web ./chart -f values.yaml --atomic --timeout 5m
"""

BAD_VALUES = """replicaCount: 1
image:
  repository: registry.gitlab.com/acme/web
  tag: latest
service:
  port: 8080
"""

GOOD_VALUES = """replicaCount: 3
image:
  repository: registry.gitlab.com/acme/web
  tag: "a1b2c3d"
resources:
  requests: {cpu: 200m, memory: 256Mi}
  limits: {cpu: "1", memory: 512Mi}
readinessProbe:
  httpGet: {path: /ready, port: 8080}
livenessProbe:
  httpGet: {path: /health, port: 8080}
podDisruptionBudget:
  enabled: true
  minAvailable: 2
securityContext:
  runAsNonRoot: true
"""

BAD_TF = """terraform {
  required_providers {
    digitalocean = { source = "digitalocean/digitalocean" }
    aws          = { source = "hashicorp/aws" }
    cloudflare   = { source = "cloudflare/cloudflare" }
  }
}

provider "digitalocean" {
  token = "dop_v1_4f8a2c9d1e7b3a605c8d2f1e9a7b4c30"
}

resource "digitalocean_kubernetes_cluster" "main" {
  name    = "platform"
  region  = "nyc3"
  version = "1.30.2-do.0"
  node_pool {
    name       = "workers"
    size       = "s-4vcpu-8gb"
    node_count = 3
  }
}

resource "digitalocean_firewall" "nodes" {
  name = "nodes"
  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = ["0.0.0.0/0"]
  }
}

resource "aws_s3_bucket" "assets" {
  bucket = "platform-assets"
  acl    = "public-read"
}

resource "cloudflare_record" "www" {
  zone_id = var.zone_id
  name    = "www"
  type    = "CNAME"
  content = "lb.example.net"
}
"""

GOOD_TF = """terraform {
  backend "s3" {
    bucket         = "platform-tfstate"
    key            = "prod/terraform.tfstate"
    dynamodb_table = "tf-lock"
  }
  required_providers {
    digitalocean = { source = "digitalocean/digitalocean", version = "~> 2.40" }
    aws          = { source = "hashicorp/aws", version = "~> 5.60" }
    cloudflare   = { source = "cloudflare/cloudflare", version = "~> 4.40" }
  }
}

provider "digitalocean" {
  token = var.do_token
}

resource "digitalocean_kubernetes_cluster" "main" {
  name         = "platform"
  region       = "nyc3"
  version      = "1.30.2-do.0"
  auto_upgrade = true
  maintenance_policy {
    start_time = "04:00"
    day        = "sunday"
  }
  node_pool {
    name       = "workers"
    size       = "s-4vcpu-8gb"
    auto_scale = true
    min_nodes  = 3
    max_nodes  = 8
  }
}

resource "aws_s3_bucket" "assets" {
  bucket = "platform-assets"
}

resource "cloudflare_record" "www" {
  zone_id = var.zone_id
  name    = "www"
  type    = "CNAME"
  content = "lb.example.net"
}
"""
