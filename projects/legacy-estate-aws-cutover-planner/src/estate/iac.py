"""Artifact generators. Every generated Terraform block must pass lint.py (tested)."""

from __future__ import annotations

import json
from math import fsum

from .classify import Placement
from .model import Estate, Host

TAGS = ('  tags = {\n    Name        = "%s"\n    Environment = var.environment\n'
        '    Owner       = var.owner\n    ManagedBy   = "terraform"\n  }\n')
HEADER = '''terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
  backend "s3" {
    bucket         = "REPLACE-tfstate"
    key            = "%s/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "REPLACE-tflock"
    encrypt        = true
  }
}

variable "environment" { type = string }
variable "owner" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "internal_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}
'''


def res_name(hid: str) -> str:
    return hid.replace("-", "_")


def _sg(h: Host) -> str:
    n = res_name(h.id)
    rules = ""
    for p in sorted(set(h.ports)):
        cidr = '"0.0.0.0/0"' if p in (80, 443) and h.role == "web" else "var.internal_cidr"
        rules += (f'  ingress {{\n    from_port   = {p}\n    to_port     = {p}\n    protocol    = "tcp"\n'
                  f"    cidr_blocks = [{cidr}]\n  }}\n")
    return (f'resource "aws_security_group" "{n}" {{\n  name_prefix = "{h.id}-"\n  vpc_id      = var.vpc_id\n{rules}'
            f"{TAGS % h.id}}}\n\n")


def _tf_block(h: Host, p: Placement) -> str:
    n = res_name(h.id)
    if p.target == "ec2":
        return (_sg(h) + f'resource "aws_instance" "{n}" {{\n  ami           = data.aws_ssm_parameter.al2023.value\n'
                f'  instance_type = "m6i.large"\n  subnet_id     = var.subnet_ids[0]\n'
                f"  vpc_security_group_ids = [aws_security_group.{n}.id]\n"
                '  metadata_options {\n    http_tokens = "required"\n  }\n'
                '  root_block_device {\n    encrypted = true\n  }\n' + TAGS % h.id + "}\n\n")
    if p.target == "ecs":
        return (_sg(h) + f'resource "aws_ecs_service" "{n}" {{\n  name            = "{h.id}"\n'
                f'  cluster         = aws_ecs_cluster.main.id\n  task_definition = aws_ecs_task_definition.{n}.arn\n'
                '  desired_count   = 2\n  launch_type     = "FARGATE"\n'
                f"  network_configuration {{\n    subnets         = var.subnet_ids\n"
                f"    security_groups = [aws_security_group.{n}.id]\n  }}\n" + TAGS % h.id + "}\n\n"
                f'resource "aws_ecs_task_definition" "{n}" {{\n  family                   = "{h.id}"\n'
                '  requires_compatibilities = ["FARGATE"]\n  network_mode             = "awsvpc"\n'
                '  cpu                      = 512\n  memory                   = 1024\n'
                '  container_definitions    = jsonencode([{ name = "app", image = "REPLACE-ecr-image", essential = true }])\n'
                + TAGS % h.id + "}\n\n")
    if p.target == "rds":
        engine = {"sqlserver": "sqlserver-se", "oracle": "oracle-se2"}.get(h.engine, h.engine or "postgres")
        return (f'resource "aws_db_instance" "{n}" {{\n  identifier                  = "{h.id}"\n  engine = "{engine}"\n'
                f'  instance_class              = "db.m6i.large"\n  allocated_storage           = {max(h.data_gb, 20)}\n'
                '  storage_encrypted           = true\n  multi_az                    = true\n'
                '  backup_retention_period     = 14\n  deletion_protection         = true\n'
                '  publicly_accessible         = false\n  manage_master_user_password = true\n'
                '  username                    = "admin"\n' + TAGS % h.id + "}\n\n")
    if p.target == "emr":
        return (f'resource "aws_emr_cluster" "{n}" {{\n  name          = "{h.id}"\n  release_label = "emr-7.1.0"\n'
                '  applications  = ["Spark", "Hive"]\n  service_role  = "REPLACE-emr-service-role"\n'
                '  security_configuration = "REPLACE-emr-encryption-config"\n' + TAGS % h.id + "}\n\n")
    if p.target == "redshift":
        return (f'resource "aws_redshift_cluster" "{n}" {{\n  cluster_identifier          = "{h.id}"\n'
                '  node_type                   = "ra3.xlplus"\n  number_of_nodes             = 2\n'
                '  database_name               = "analytics"\n  master_username             = "admin"\n'
                '  manage_master_password      = true\n  encrypted                   = true\n'
                '  publicly_accessible         = false\n' + TAGS % h.id + "}\n\n")
    if p.target == "sagemaker":
        return (f'resource "aws_sagemaker_notebook_instance" "{n}" {{\n  name                   = "{h.id}"\n'
                '  instance_type          = "ml.g5.xlarge"\n  role_arn               = "REPLACE-sagemaker-role"\n'
                '  root_access            = "Disabled"\n  direct_internet_access = "Disabled"\n'
                '  subnet_id              = var.subnet_ids[0]\n' + TAGS % h.id + "}\n\n")
    if p.target == "efs":
        return (f'resource "aws_efs_file_system" "{n}" {{\n  encrypted        = true\n'
                '  performance_mode = "generalPurpose"\n' + TAGS % h.id + "}\n\n")
    if p.target == "elasticache":
        return (f'resource "aws_elasticache_replication_group" "{n}" {{\n  replication_group_id       = "{h.id}"\n'
                '  description                = "migrated cache"\n  node_type                  = "cache.m6g.large"\n'
                '  num_cache_clusters         = 2\n  at_rest_encryption_enabled = true\n'
                '  transit_encryption_enabled = true\n' + TAGS % h.id + "}\n\n")
    return f"# {h.id}: no automated target, a person decides (see the plan)\n\n"


def terraform(est: Estate, placements: dict[str, Placement]) -> str:
    out = [HEADER % est.name.lower().replace(" ", "-")]
    if any(p.target == "ecs" for p in placements.values()):
        out.append('resource "aws_ecs_cluster" "main" {\n  name = "migrated"\n  setting {\n    name  = "containerInsights"\n'
                   '    value = "enabled"\n  }\n' + TAGS % "migrated" + "}\n\n")
    out += [_tf_block(h, placements[h.id]) for h in est.hosts]
    return "".join(out)


def cloudformation(est: Estate, placements: dict[str, Placement]) -> str:
    lines = ["AWSTemplateFormatVersion: '2010-09-09'", "Description: migrated estate (EC2 and RDS subset)",
             "Parameters:", "  Environment: {Type: String}", "  Owner: {Type: String}", 
             "  SubnetId: {Type: AWS::EC2::Subnet::Id}",
             "  AmiId: {Type: 'AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>', "
             "Default: /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64}", "Resources:"]
    skipped = []
    for h in est.hosts:
        p, n = placements[h.id], "".join(w.capitalize() for w in h.id.split("-"))
        tags = (f"      Tags:\n        - {{Key: Name, Value: {h.id}}}\n        - {{Key: Environment, Value: !Ref Environment}}\n"
                "        - {Key: Owner, Value: !Ref Owner}\n        - {Key: ManagedBy, Value: cloudformation}")
        if p.target == "ec2":
            lines += [f"  {n}:", "    Type: AWS::EC2::Instance", "    Properties:", "      InstanceType: m6i.large",
                      "      ImageId: !Ref AmiId", "      SubnetId: !Ref SubnetId",
                      "      MetadataOptions: {HttpTokens: required}",
                      "      BlockDeviceMappings:", "        - DeviceName: /dev/xvda", 
                      "          Ebs: {Encrypted: true, VolumeSize: 30}", tags]
        elif p.target == "rds":
            lines += [f"  {n}:", "    Type: AWS::RDS::DBInstance", "    DeletionPolicy: Snapshot", "    Properties:",
                      f"      Engine: {h.engine or 'postgres'}", "      DBInstanceClass: db.m6i.large",
                      f"      AllocatedStorage: {max(h.data_gb, 20)}", "      StorageEncrypted: true", "      MultiAZ: true",
                      "      BackupRetentionPeriod: 14", "      PubliclyAccessible: false",
                      "      ManageMasterUserPassword: true",
                      "      MasterUsername: admin", tags]
        else:
            skipped.append(f"{h.id} ({p.target})")
    if skipped:
        lines.append("# terraform only in this demo: " + ", ".join(skipped))
    return "\n".join(lines) + "\n"


def jenkinsfile(est: Estate) -> str:
    return f"""pipeline {{
  agent {{ label 'terraform' }}
  options {{ timestamps(); disableConcurrentBuilds() }}
  environment {{ TF_IN_AUTOMATION = '1' }}
  stages {{
    stage('Validate') {{ steps {{ sh 'terraform fmt -check && terraform init -input=false && terraform validate' }} }}
    stage('Lint') {{ steps {{ sh 'tflint --recursive && python -m estate.lint main.tf' }} }}
    stage('Plan') {{
      steps {{ sh 'terraform plan -input=false -out=tfplan' ; archiveArtifacts 'tfplan' }}
    }}
    stage('Approve') {{
      when {{ branch 'main' }}
      steps {{ input message: 'Apply the {est.name} plan to production?', submitter: 'release-managers' }}
    }}
    stage('Apply') {{
      when {{ branch 'main' }}
      steps {{ sh 'terraform apply -input=false tfplan' }}
    }}
  }}
  post {{ failure {{ echo 'Plan or apply failed: nothing past the failed stage ran' }} }}
}}
"""


def consul_checks(est: Estate, placements: dict[str, Placement]) -> str:
    out = []
    for h in est.hosts:
        if placements[h.id].target == "manual-review" or not h.ports:
            continue
        port = h.ports[0]
        http = port in (80, 443, 8080, 8443, 3000, 9000)
        scheme = "https" if port in (443, 8443) else "http"
        probe = {"http": f"{scheme}://localhost:{port}/health"} if http else {"tcp": f"localhost:{port}"}
        check = {**probe, "interval": "10s", "timeout": "2s"}
        out.append({"service": {"name": h.id, "port": port, "tags": [placements[h.id].target],
                                "checks": [{"name": f"{h.id} up", **check}]}})
    return json.dumps(out, indent=2)


def transfer_hours(gb: int, mbps: int = 500) -> float:
    return round(fsum([gb * 8000 / mbps / 3600]), 1)


def runbook(est: Estate, placements: dict[str, Placement]) -> list[dict]:
    steps = []
    for i, wave in enumerate(est.waves(), 1):
        items = []
        for hid in wave:
            h, p = est.host(hid), placements[hid]
            sync = ("AWS DMS full load plus CDC" if p.target == "rds" else "rsync/DataSync" if h.data_gb else "none")
            items.append({"host": hid, "target": p.target, "provision": f"terraform apply -target for {hid}",
                          "data": sync, "hours": transfer_hours(h.data_gb) if h.data_gb else 0.0,
                          "verify": ("a person decides the target first" if p.target == "manual-review"
                                     else f"Consul check '{hid} up' passing for 10 min"),
                          "rollback": "point DNS back at the legacy host; keep it read-only for 7 days"})
        steps.append({"wave": i, "hosts": items, "hours": round(fsum(x["hours"] for x in items), 1)})
    return steps
