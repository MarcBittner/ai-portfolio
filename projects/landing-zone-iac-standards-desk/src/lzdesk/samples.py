from .standards import report

BAD_MODULE = '''terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "VpcName" {
  default = "core"
}

variable "cidr" {
  type = string
}

module "logging" {
  source = "git::https://example.com/platform/logging.git"
}

resource "aws_s3_bucket" "logs" {
  bucket = "core-logs"
}

resource "aws_db_instance" "main" {
  identifier = "core"
  password   = "hunter2hunter2"
}

resource "aws_security_group" "web" {
  name = "web"
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

output "bucket" {
  value = aws_s3_bucket.logs.id
}
'''

GOOD_MODULE = '''terraform {
  required_version = ">= 1.6, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

variable "name" {
  type        = string
  description = "Bucket name prefix"
}

variable "tags" {
  type        = map(string)
  description = "Tags merged into every resource"
}

module "kms" {
  source  = "terraform-aws-modules/kms/aws"
  version = "3.1.0"
}

resource "aws_s3_bucket" "logs" {
  bucket = "${var.name}-logs"
  tags   = merge(var.tags, { Name = "${var.name}-logs" })
}

output "bucket_id" {
  description = "Id of the log bucket"
  value       = aws_s3_bucket.logs.id
}
'''

REPO = [
    {"path": "modules/ci-runner-pool", "domain": "CI/CD platform", "owner": "ci-team", "source": GOOD_MODULE.replace("logs", "runner_cache").replace("Bucket name prefix", "Runner pool name prefix")},
    {"path": "modules/eks-cluster", "domain": "Kubernetes platform", "owner": "k8s-team", "source": GOOD_MODULE.replace("logs", "etcd_backup").replace("Bucket name prefix", "Cluster name prefix")},
    {"path": "modules/eks-addons", "domain": "Kubernetes platform", "owner": "k8s-team", "source": GOOD_MODULE.replace('  tags   = merge(var.tags, { Name = "${var.name}-logs" })\n', "").replace("logs", "addons")},
    {"path": "modules/org-foundations", "domain": "Cloud foundations", "owner": "cloud-team", "source": BAD_MODULE},
    {"path": "modules/vpc-hub", "domain": "Cloud foundations", "owner": "cloud-team", "source": GOOD_MODULE.replace("logs", "flow").replace("Bucket name prefix", "Hub name prefix")},
]

DOMAINS = {
    "CI/CD platform": {"slo": "p95 queue wait under 2 min, 99.5% job start success", "risk": "runner pool has one AZ", "next": "split pools per trust tier, add OIDC to every deploy job"},
    "Kubernetes platform": {"slo": "99.9% API availability, upgrades within 30 days of release", "risk": "add-on versions drift across clusters", "next": "pin add-ons per cluster class, enforce network policy by default"},
    "Cloud foundations": {"slo": "new account vended in under 1 day, zero overlapping CIDRs", "risk": "foundation module has unpinned sources and a literal secret", "next": "block merges that fail the standards gate"},
}


def scan() -> dict:
    mods, domains = [], {d: {"modules": 0, "passing": 0, **v} for d, v in DOMAINS.items()}
    for m in REPO:
        r = report(m["source"])
        mods.append({"path": m["path"], "domain": m["domain"], "owner": m["owner"], "errors": r["errors"], "warnings": r["warnings"], "gate": r["gate"], "score": r["score"]})
        d = domains[m["domain"]]
        d["modules"] += 1
        d["passing"] += r["gate"] == "pass"
    return {"modules": mods, "domains": domains, "blocked": sum(m["gate"] == "block" for m in mods)}
