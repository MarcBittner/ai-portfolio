"""Synthetic, fictional estates and a hand-built Terraform file."""

from __future__ import annotations

import copy

ESTATE = {
    "name": "orders platform",
    "hosts": [
        {"id": "lb-01", "os": "linux", "role": "web", "ports": [443, 80], "depends_on": ["app-01", "app-02"],
         "notes": "haproxy, TLS terminated here"},
        {"id": "app-01", "os": "linux", "role": "app", "ports": [8080], "depends_on": ["db-orders", "cache-01"],
         "notes": "java war on tomcat, deployed by hand from a jenkins job"},
        {"id": "app-02", "os": "linux", "role": "app", "ports": [8080], "depends_on": ["db-orders", "cache-01"],
         "notes": "docker compose stack, same image as app-01"},
        {"id": "db-orders", "os": "linux", "role": "db", "engine": "postgres", "ports": [5432], "data_gb": 900,
         "notes": "primary, nightly dump to NAS"},
        {"id": "cache-01", "os": "linux", "role": "cache", "ports": [6379], "notes": "redis 5, no persistence"},
        {"id": "jenkins-01", "os": "linux", "role": "jenkins", "ports": [8080], "data_gb": 120,
         "notes": "single controller, 40 hand-edited jobs, bitbucket webhooks"},
        {"id": "graphite-01", "os": "linux", "role": "monitoring", "ports": [2003, 3000], "data_gb": 300,
         "notes": "graphite and grafana, whisper files on local disk"},
        {"id": "etl-01", "os": "linux", "role": "other", "data_gb": 2500, "depends_on": ["db-orders"],
         "notes": "nightly hadoop and spark jobs read orders, write parquet to local HDFS"},
        {"id": "report-01", "os": "linux", "role": "other", "data_gb": 800, "depends_on": ["etl-01"],
         "notes": "olap cube for finance, queried from tableau, warehouse-style star schema"},
        {"id": "files-01", "os": "linux", "role": "other", "ports": [2049], "data_gb": 600,
         "notes": "nfs export of shared files mounted by the app servers"},
        {"id": "scoring-01", "os": "linux", "role": "other", "data_gb": 150, "depends_on": ["db-orders"],
         "notes": "weekly python job that scores churn risk for every customer"},
        {"id": "legacy-fax", "os": "windows", "role": "other", "ports": [3389],
         "notes": "vendor appliance of unknown purpose, nobody has the password"},
    ],
}

PAYMENTS = {
    "name": "card payments data center",
    "hosts": [
        {"id": "edge-lb", "os": "linux", "role": "web", "ports": [443], "depends_on": ["auth-api-01", "auth-api-02"],
         "notes": "f5 pair, TLS for the card authorization API, partners allow-list the public IP"},
        {"id": "auth-api-01", "os": "linux", "role": "app", "ports": [8443], "depends_on": ["ledger-db", "token-cache"],
         "notes": "docker container, card authorization service, p99 budget 150 ms"},
        {"id": "auth-api-02", "os": "linux", "role": "app", "ports": [8443], "depends_on": ["ledger-db", "token-cache"],
         "notes": "docker container, second node of the authorization service"},
        {"id": "ledger-db", "os": "linux", "role": "db", "engine": "postgres", "ports": [5432], "data_gb": 1400,
         "notes": "core ledger, synchronous replica in the second hall, PCI scope"},
        {"id": "token-cache", "os": "linux", "role": "cache", "ports": [6379], "notes": "redis, card token lookups"},
        {"id": "portal-01", "os": "windows", "role": "app", "ports": [443], "depends_on": ["ledger-db"],
         "notes": ".NET merchant portal on IIS"},
        {"id": "settle-01", "os": "linux", "role": "other", "data_gb": 200, "depends_on": ["ledger-db"],
         "notes": "nightly cron that builds settlement files for the card networks"},
        {"id": "sftp-01", "os": "linux", "role": "other", "ports": [22, 2049], "data_gb": 500, "depends_on": ["settle-01"],
         "notes": "nfs share of settlement files, banks pull them over sftp"},
        {"id": "risk-dw", "os": "linux", "role": "other", "data_gb": 3000, "depends_on": ["ledger-db"],
         "notes": "olap warehouse for chargeback and fraud reporting"},
        {"id": "fraud-score", "os": "linux", "role": "other", "data_gb": 80, "depends_on": ["ledger-db"],
         "notes": "python job that flags suspicious merchants overnight"},
        {"id": "siem-01", "os": "linux", "role": "monitoring", "ports": [514], "data_gb": 900,
         "notes": "syslog collector, one year of audit logs kept for the auditors"},
        {"id": "hsm-01", "os": "other", "role": "other", "ports": [1500],
         "notes": "hardware security module appliance holding the PIN keys"},
    ],
}

SMALL = {
    "name": "small blog",
    "hosts": [
        {"id": "web-01", "os": "linux", "role": "web", "ports": [443], "depends_on": ["db-01"], "notes": "wordpress"},
        {"id": "db-01", "os": "linux", "role": "db", "engine": "mysql", "ports": [3306], "data_gb": 20, "notes": ""},
    ],
}

CYCLE = {
    "name": "cyclic",
    "hosts": [
        {"id": "a", "role": "app", "depends_on": ["b"]},
        {"id": "b", "role": "app", "depends_on": ["a"]},
    ],
}

BAD_TERRAFORM = '''resource "aws_instance" "app01" {
  ami           = "ami-0abcdef1234567890"
  instance_type = "m4.large"
  root_block_device {
    volume_size = 100
  }
}

resource "aws_security_group" "app01" {
  name = "app01"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "app01" }
}

resource "aws_db_instance" "orders" {
  engine                  = "postgres"
  instance_class          = "db.m5.large"
  allocated_storage       = 500
  username                = "admin"
  password                = "Summer2019!"
  publicly_accessible     = true
  backup_retention_period = 1
  tags = { Environment = "prod", Owner = "ops" }
}
'''

SAMPLES = {"payments": PAYMENTS, "estate": ESTATE, "small": SMALL, "cycle": CYCLE}


def sample(name: str) -> dict:
    return copy.deepcopy(SAMPLES[name])


EVAL_HOSTS = [
    ({"id": "e1", "role": "web", "notes": "nginx"}, "ec2"),
    ({"id": "e2", "role": "app", "notes": "docker compose"}, "ecs"),
    ({"id": "e3", "role": "app", "os": "windows", "notes": "docker desktop"}, "ec2"),
    ({"id": "e4", "role": "db", "engine": "mysql"}, "rds"),
    ({"id": "e5", "role": "db", "engine": "sqlserver"}, "rds"),
    ({"id": "e6", "role": "cache"}, "elasticache"),
    ({"id": "e7", "role": "bigdata"}, "emr"),
    ({"id": "e8", "role": "ml"}, "sagemaker"),
    ({"id": "e9", "role": "jenkins"}, "ec2"),
    ({"id": "n1", "role": "other", "notes": "nightly spark job on hdfs"}, "emr"),
    ({"id": "n2", "role": "other", "notes": "olap cube for finance"}, "redshift"),
    ({"id": "n3", "role": "other", "notes": "nfs share mounted by servers"}, "efs"),
    ({"id": "n4", "role": "other", "notes": "gpu box training a model"}, "sagemaker"),
    ({"id": "n5", "role": "other", "notes": "redis sessions"}, "elasticache"),
    ({"id": "n6", "role": "other", "notes": "cron scripts copying csv files"}, "ec2"),
    ({"id": "n7", "role": "other", "notes": "vendor appliance of unknown purpose"}, "manual-review"),
    ({"id": "n8", "role": "db", "engine": "informix", "notes": "ancient"}, "manual-review"),
]
