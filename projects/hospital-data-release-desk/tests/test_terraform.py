import pytest
from small import TF

from releasedesk import terraform
from releasedesk.sources import InputError

RULES = {"regions": ["us-east-1"], "raw_retention_days": 30, "access_log_days": 365}


def states(text, **rules):
    return {k: v.ok for k, v in terraform.check(text, {**RULES, **rules}).items()}


def test_a_correct_landing_zone_passes():
    assert set(states(TF).values()) == {True}


def test_versioned_bucket_without_noncurrent_expiry_keeps_raw_files_for_ever():
    text = TF.replace("noncurrent_version_expiration {\n      noncurrent_days = 6\n    }", "")
    got = terraform.check(text, RULES)["retention"]
    assert got.ok is False and "older versions" in got.found


@pytest.mark.parametrize("days, ok", [(22, True), (23, False)])
def test_retention_adds_both_steps_and_a_day_of_rounding_for_each(days, ok):
    # 22 + 1 + 6 + 1 = 30
    assert states(TF.replace("days = 21", f"days = {days}"))["retention"] is ok


def test_disabled_or_prefixed_rule_does_not_count():
    assert states(TF.replace('status = "Enabled"\n    filter', 'status = "Disabled"\n    filter'))["retention"] is False
    assert states(TF.replace("filter {}", 'filter {\n      prefix = "tmp/"\n    }'))["retention"] is False


def test_a_missing_desktop_setting_is_an_open_door():
    assert states(TF.replace('"FILE_DOWNLOAD"', '"FILE_UPLOAD"'))["local_copies"] is False


def test_an_unknown_variable_is_not_a_pass():
    assert states(TF.replace('default = "us-east-1"', 'type = string'))["region"] is None


def test_second_provider_in_another_region_fails():
    assert states(TF + '\nprovider "aws" {\n  alias = "b"\n  region = "eu-west-1"\n}\n')["region"] is False


BROKEN = {
    "retention": ("days = 21", "days = 90"),
    "encryption": ('"aws:kms"', '"AES256"'),
    "local_copies": ('"FILE_DOWNLOAD"\n    permission = "DISABLED"', '"FILE_DOWNLOAD"\n    permission = "ENABLED"'),
    "public_access": ("block_public_policy     = true", "block_public_policy     = false"),
    "access_log": ('resource "aws_s3_bucket_logging" "raw"', 'resource "aws_s3_bucket_logging" "other"'),
}


@pytest.mark.parametrize("name", BROKEN)
def test_the_written_change_passes_the_same_check(name):
    text = TF.replace(*BROKEN[name])
    if name == "access_log":
        text = text.replace("bucket        = aws_s3_bucket.raw.id", "bucket        = aws_s3_bucket.logs.id")
    assert states(text)[name] is False
    fixed = terraform.fix(text, [name], RULES)
    assert set(states(fixed).values()) == {True}
    assert 'name = "research"' in fixed


def test_short_log_retention_is_found_and_fixed():
    text = TF + """
resource "aws_s3_bucket_lifecycle_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id
  rule {
    id     = "old"
    status = "Enabled"
    expiration {
      days = 90
    }
  }
}
"""
    assert states(text)["access_log"] is False
    assert states(terraform.fix(text, ["access_log"], RULES))["access_log"] is True


def test_broken_terraform_names_the_file():
    with pytest.raises(InputError) as e:
        terraform.check('resource "aws_s3_bucket" {{{', RULES)
    assert e.value.where == "main.tf"
