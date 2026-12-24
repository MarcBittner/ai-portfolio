"""Things a real estate contains that this reader cannot settle. None of them may end in the verdict kept."""

import pytest
from helpers import BASE_SETTINGS, PROVIDERS, bucket, copy_rule, database, deployment, facts
from test_judge import BACKUP, COPY_TIME, KEY, REPLICA, TAG
from test_schedule import RECOVERY_CLUSTER, STATELESS

from promisedesk import view
from promisedesk.verdict import check


def verdict(manifests, extra="", tf=""):
    result = check(PROVIDERS + STATELESS + RECOVERY_CLUSTER + tf, manifests, BASE_SETTINGS + extra)
    return view.check(result)["promises"][0]


@pytest.mark.parametrize("switch", ["count = var.recovery ? 1 : 0", "for_each = var.copies"])
def test_a_copy_behind_a_switch_that_cannot_be_read_is_unknown(switch):
    replica = database(REPLICA.format(provider="recovery", key=f"{KEY}\n  {switch}"))
    assert replica.state == "unknown" and "aws_db_instance.copy" in replica.reason
    rule = copy_rule().replace("  rule {", f"  {switch}\n  rule {{", 1)
    assert bucket(rule).state == "unknown"
    plan = BACKUP.format(vault="recovery", schedule="cron(0 9 * * ? *)", keep=35, select=TAG.format("nightly"))
    assert database(plan.replace('  name = "nightly"\n  rule', f'  {switch}\n  name = "nightly"\n  rule'), COPY_TIME).state == "unknown"


def test_a_switch_that_can_be_read_is_read():
    assert database(REPLICA.format(provider="recovery", key=f"{KEY}\n  count = 1")).state == "copied"
    assert database(REPLICA.format(provider="recovery", key=f"{KEY}\n  count = 0")).state == "lost"


def test_a_cluster_behind_a_switch_counts_as_not_built():
    tf = RECOVERY_CLUSTER.replace('  name     = "recovery"', '  name     = "recovery"\n  count    = var.recovery ? 1 : 0')
    assert not facts(tf).cluster
    assert not facts(RECOVERY_CLUSTER.replace("aws.recovery\n}", "aws.recovery\n  count = var.on ? 1 : 0\n}", 1)).network


def test_rules_written_as_dynamic_blocks_are_unknown_not_lost():
    dynamic = """
resource "aws_s3_bucket_replication_configuration" "docs" {
  bucket = aws_s3_bucket.docs.id
  dynamic "rule" {
    for_each = var.rules
    content {
      status = "Enabled"
    }
  }
}
"""
    assert bucket(dynamic).state == "unknown"
    table = """
resource "aws_dynamodb_table" "t" {
  name = "events"
  dynamic "replica" {
    for_each = var.regions
    content {
      region_name = replica.value
    }
  }
}
"""
    assert facts(table, {"EVENTS_TABLE": "events"}).stores["events"].state == "unknown"


def test_a_secret_whose_replica_key_cannot_be_read_counts_as_lost():
    tf = """
resource "aws_secretsmanager_secret" "a" {
  name = "prod/a"
  replica {
    region     = "us-east-2"
    kms_key_id = var.key
  }
}
"""
    external = """---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata: {name: a, namespace: prod}
spec: {dataFrom: [{extract: {key: prod/a}}]}
"""
    found = facts(tf, manifests=from_secret("a") + external)
    assert found.secrets == {"prod/a": False} and "cannot be read" in found.why["secret prod/a"][0]


def from_secret(name, kind="secretRef"):
    return deployment().rstrip("\n") + f"\n          envFrom:\n            - {kind}: {{name: {name}}}\n"


def test_a_service_that_gets_its_addresses_from_a_secret_is_unknown():
    found = verdict(from_secret("app-secrets"))
    assert found["verdict"] == "unknown" and "app-secrets" in found["causes"][0]["text"]
    assert verdict(from_secret("app-secrets"), "uses: {app: []}\n")["verdict"] == "kept"


def test_a_config_map_that_is_not_in_the_file_is_unknown():
    found = verdict(from_secret("settings", "configMapRef"))
    assert found["verdict"] == "unknown" and "settings" in found["causes"][0]["text"]


def test_a_service_that_is_called_but_not_in_the_file_is_unknown():
    found = verdict(deployment(env={"LEDGER_URL": "http://ledger.money.svc.cluster.local:80/v1"}))
    assert found["verdict"] == "unknown" and "ledger.money" in found["causes"][0]["text"]


def test_no_number_stands_for_data_nobody_can_judge():
    unknown = verdict(deployment(env={"DB_HOST": "somewhere.internal"}))
    assert unknown["loss"] == "not known" and unknown["back"].endswith("or more")
    late = verdict(deployment(env={"DB_HOST": "somewhere.internal"}), "measured: {scale_up_cluster: 9h}\n")
    assert late["verdict"] == "late" and late["loss"] == "not known"
    assert "somewhere.internal" in late["sentence"] and any("somewhere" in c["text"] for c in late["causes"])
