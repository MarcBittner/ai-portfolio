"""Synthetic `terraform show -json` plans for an engineering compute platform on AWS and Google Cloud."""

from __future__ import annotations

import json


def _rc(address: str, after: dict) -> dict:
    rtype, name = address.split(".", 1)
    return {"address": address, "type": rtype, "name": name, "change": {"actions": ["create"], "after": after}}


def _policy(actions, resources) -> str:
    return json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": actions, "Resource": resources}]})


def _plan(fixed: bool) -> dict:
    vpn = ["10.20.0.0/16"]
    world = ["0.0.0.0/0"]
    tags = {"owner": "sim-platform", "cost_center": "rnd-210"}
    imds = [{"http_tokens": "required" if fixed else "optional"}]
    block = {k: True for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")}
    resources = [
        _rc("aws_instance.hpc_login", {"metadata_options": imds, "tags": tags}),
        _rc("aws_instance.license_server", {
            "metadata_options": imds, "tags": tags if fixed else {"Name": "licenses"},
            "user_data": "start-license --config /etc/lic" if fixed else "export DB_PASSWORD=example-not-real-123\nstart-license"}),
        _rc("aws_security_group.hpc_ssh", {"ingress": [{"from_port": 22, "to_port": 22, "protocol": "tcp", "cidr_blocks": vpn if fixed else world}]}),
        _rc("aws_security_group.web", {"ingress": [{"from_port": 443, "to_port": 443, "protocol": "tcp", "cidr_blocks": world}]}),
        _rc("aws_iam_policy.job_runner", {"policy": _policy(["s3:GetObject", "s3:PutObject"], "arn:aws:s3:::sim-results/*") if fixed else _policy("*", "*")}),
        _rc("aws_s3_bucket_public_access_block.results", block),
        _rc("aws_s3_bucket_public_access_block.cad_exports", block if fixed else {**block, "block_public_policy": False}),
        _rc("aws_db_instance.docs", {"backup_retention_period": 14 if fixed else 1, "tags": tags}),
        _rc("aws_acm_certificate.docs", {"validation_method": "DNS"}),
        _rc("aws_cloudtrail.org", {"is_multi_region_trail": True, "enable_log_file_validation": True}),
        _rc("google_compute_firewall.notebook_admin", {"direction": "INGRESS", "source_ranges": ["35.235.240.0/20"] if fixed else world,
                                                       "allow": [{"protocol": "tcp", "ports": ["22"]}]}),
        _rc("google_project_iam_member.analyst", {"role": "roles/bigquery.dataViewer" if fixed else "roles/editor", "member": "group:analysts@example.com"}),
        _rc("google_storage_bucket.mesh_archive", {"public_access_prevention": "enforced" if fixed else "inherited"}),
        _rc("google_compute_instance.postproc", {"labels": tags, "metadata": {}}),
        _rc("aws_efs_file_system.scratch", {"encrypted": True}),
        _rc("aws_sns_topic.alerts", {}),
    ]
    return {"format_version": "1.2", "resource_changes": resources}


def before() -> dict:
    return _plan(False)


def after() -> dict:
    return _plan(True)


SAMPLES = {"before": before, "after": after}
