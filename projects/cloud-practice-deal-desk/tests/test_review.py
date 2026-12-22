import pytest

from dealdesk.review import review
from dealdesk.terraform import REFERENCE_PARTS, blocks, reference


@pytest.mark.parametrize("offering", sorted(REFERENCE_PARTS))
def test_reference_architecture_passes_every_standard(offering):
    assert review(reference(offering, "acme")) == []


def ids(design):
    return sorted(f["id"] for f in review(design))


@pytest.mark.parametrize("offering,old,new,rule", [
    ("migration", "storage_encrypted           = true", "storage_encrypted = false", "SEC-1"),
    ("migration", "to_port     = 443", "to_port     = 8080", "SEC-2"),
    ("iac-cicd", 'Action = ["eks:DescribeCluster", "ecr:PutImage"]', 'Action = "*"', "SEC-3"),
    ("migration", "manage_master_user_password = true", 'password = "hunter2"', "SEC-4"),
    ("migration", "multi_az                    = true", "multi_az = false", "SCA-1"),
    ("containers", "min_size     = 2", "min_size     = 1", "SCA-2"),
    ("containers", 'backend "s3"', "cloud_off", "QUA-1"),
    ("containers", ', version = "~> 5.60"', "", "QUA-2"),
    ("containers", "enabled_cluster_log_types", "log_types_unused", "QUA-3"),
    ("containers", "cost_center", "team", "COST-1"),
    ("containers", "m6i.large", "m6i.16xlarge", "COST-2"),
])
def test_each_standard_catches_its_fault(offering, old, new, rule):
    good = reference(offering, "acme")
    assert old in good
    assert rule in ids(good.replace(old, new))


def test_unreadable_design_blocks():
    assert ids('resource "aws_db_instance" "x" {') == ["PARSE"]
    assert "QUA-1" in ids("")
    with pytest.raises(ValueError):
        blocks("a {")
