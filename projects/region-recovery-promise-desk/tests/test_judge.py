"""What survives the loss of a region, case by case, worked out from the AWS documentation."""

import pytest
from helpers import KMS_SELECTED, bucket, copy_rule, database, deployment, facts, kms_target

from promisedesk.cron import longest_gap_minutes

REPLICA = """
resource "aws_db_instance" "copy" {{
  provider            = aws.{provider}
  identifier          = "main-db-recovery"
  replicate_source_db = aws_db_instance.main.arn
  {key}
}}
"""
KEY = "kms_key_id = aws_kms_key.recovery.arn"


def test_a_second_zone_and_local_backups_do_not_survive_the_region():
    store = database("")
    assert store.state == "lost"
    assert "multi_az" in store.reason and "zone" in store.reason


def test_a_replica_in_the_recovery_region_survives_with_its_lag():
    store = database(REPLICA.format(provider="recovery", key=KEY), "measured: {replica_lag: 2m}\n")
    assert (store.state, store.method, store.loss) == ("copied", "replica", 2)


def test_an_encrypted_replica_needs_a_key_in_the_recovery_region():
    assert database(REPLICA.format(provider="recovery", key="")).state == "lost"
    home = database(REPLICA.format(provider="recovery", key="kms_key_id = aws_kms_key.home.arn"))
    assert home.state == "lost" and "key" in home.reason
    assert database(REPLICA.format(provider="recovery", key=""), encrypted=False).state == "copied"


def test_a_key_that_cannot_be_read_is_not_called_safe():
    assert database(REPLICA.format(provider="recovery", key="kms_key_id = var.key")).state == "unknown"


def test_a_replica_cannot_exist_when_the_source_keeps_no_backups():
    assert database(REPLICA.format(provider="recovery", key=KEY), backups=0).state == "lost"


def test_a_replica_in_the_lost_region_or_a_third_region_is_not_a_way_back():
    in_home = REPLICA.format(provider="recovery", key=KEY).replace("provider            = aws.recovery\n", "\n")
    assert database(in_home).state == "lost"
    assert database(REPLICA.format(provider="third", key=KEY)).state == "unknown"


def test_copied_backups_and_logs_restore_to_minutes_before_the_loss():
    tf = """
resource "aws_db_instance_automated_backups_replication" "main" {
  provider               = aws.recovery
  source_db_instance_arn = aws_db_instance.main.arn
  kms_key_id             = aws_kms_key.recovery.arn
}
"""
    store = database(tf, "measured: {log_copy_delay: 12m}\n")
    assert (store.state, store.method, store.loss) == ("copied", "logs", 12)


BACKUP = """
resource "aws_backup_vault" "home" {{
  name = "home"
}}
resource "aws_backup_vault" "away" {{
  provider    = aws.{vault}
  name        = "away"
  kms_key_arn = aws_kms_key.recovery.arn
}}
resource "aws_backup_plan" "nightly" {{
  name = "nightly"
  rule {{
    rule_name         = "nightly"
    target_vault_name = aws_backup_vault.home.name
    schedule          = "{schedule}"
    copy_action {{
      destination_vault_arn = aws_backup_vault.away.arn
      lifecycle {{
        delete_after = {keep}
      }}
    }}
  }}
}}
resource "aws_backup_selection" "nightly" {{
  name         = "nightly"
  plan_id      = aws_backup_plan.nightly.id
  iam_role_arn = "arn:aws:iam::111122223333:role/backup"
  {select}
}}
"""
TAG = 'selection_tag {{\n    type  = "STRINGEQUALS"\n    key   = "backup"\n    value = "{}"\n  }}'
COPY_TIME = "stores: {main-db: {copy: 70m}}\n"


def backup(vault="recovery", schedule="cron(0 9 * * ? *)", keep=35, select=None):
    select = select or TAG.format("nightly")
    return database(BACKUP.format(vault=vault, schedule=schedule, keep=keep, select=select), COPY_TIME)


def test_a_nightly_copy_loses_a_day_and_the_copy_time():
    store = backup()
    # The worst moment is just before a new copy lands: 24 h between runs plus 70 min of copying.
    assert (store.state, store.method, store.loss) == ("copied", "backup", 1510)


def test_a_backup_plan_that_does_not_pick_the_database_does_not_help():
    store = backup(select=TAG.format("weekly"))
    assert store.state == "lost" and "backup = weekly" in store.reason
    assert backup(select="resources = [aws_db_instance.main.arn]").state == "copied"
    assert backup(select='resources = ["*"]\n  not_resources = [aws_db_instance.main.arn]').state == "lost"
    assert backup(select='resources = ["arn:aws:rds:us-west-2:111122223333:db:other"]').state == "lost"


def test_a_backup_copy_into_the_lost_region_does_not_help():
    store = backup(vault="recovery").state, database(
        BACKUP.format(vault="recovery", schedule="cron(0 9 * * ? *)", keep=35, select=TAG.format("nightly")).replace(
            "provider    = aws.recovery\n", "\n"
        ),
        COPY_TIME,
    )
    assert store[0] == "copied" and store[1].state == "lost"


def test_a_copy_deleted_before_the_next_one_lands_is_not_counted():
    store = backup(schedule="cron(0 9 ? * SUN *)", keep=7)
    assert store.state == "lost" and "7 days" in store.reason
    assert backup(schedule="cron(0 9 ? * SUN *)", keep=8).state == "copied"


@pytest.mark.parametrize(
    ("expression", "hours"),
    [
        ("cron(0 9 * * ? *)", 24),
        ("cron(0 */6 * * ? *)", 6),
        ("cron(0 0/12 * * ? *)", 12),
        ("cron(30 1,13 * * ? *)", 12),
        ("cron(0 5 ? * MON-FRI *)", 72),
        ("cron(0 5 ? * 1 *)", 168),
        ("cron(0 5 1 * ? *)", 744),
        ("cron(0 2,4 * * ? *)", 22),
    ],
)
def test_longest_gap_between_backups(expression, hours):
    assert longest_gap_minutes(expression) == hours * 60


def test_a_schedule_that_cannot_be_read_is_unknown():
    assert longest_gap_minutes("cron(0 5 L * ? *)") is None
    assert longest_gap_minutes("rate(1 day)") is None
    assert longest_gap_minutes("cron(0 99 * * ? *)") is None
    assert backup(schedule="cron(0 5 L * ? *)").state == "unknown"


def test_a_plain_bucket_rule_copies_everything():
    store = bucket(copy_rule(), "copied_older_data: {docs: done}\nmeasured: {object_copy_delay: 15m}\n")
    assert (store.state, store.loss) == ("copied", 15)


def test_kms_objects_are_skipped_without_a_word():
    store = bucket(copy_rule(), encryption="aws:kms")
    assert store.state == "lost" and "sse_kms_encrypted_objects" in store.reason
    assert bucket(copy_rule(), encryption="AES256").state == "copied"
    whole = copy_rule(KMS_SELECTED, kms_target("aws_kms_key.recovery.arn"))
    assert bucket(whole, encryption="aws:kms").state == "copied"
    wrong_key = copy_rule(KMS_SELECTED, kms_target("aws_kms_key.home.arn"))
    assert bucket(wrong_key, encryption="aws:kms").state == "lost"


def test_bucket_rules_that_copy_only_part_or_nothing():
    assert bucket("").state == "lost"
    assert bucket(copy_rule(status="Disabled")).state == "lost"
    assert bucket(copy_rule('filter {\n prefix = "2026/"\n }')).state == "lost"
    assert bucket(copy_rule("filter {}")).state == "copied"
    assert bucket(copy_rule(), versioned=False).state == "lost"


def test_a_destination_that_is_not_in_the_files_is_unknown():
    assert bucket(copy_rule(target='"arn:aws:s3:::somewhere-else"')).state == "unknown"


def test_objects_older_than_the_rule_are_not_assumed_copied():
    store = bucket(copy_rule(), "")
    assert store.state == "unknown" and "before the rule" in store.reason
    planned = bucket(copy_rule(), "copied_older_data: {docs: planned}\n")
    assert planned.state == "copied" and "batch copy" in planned.condition


def test_a_reference_nobody_can_match_is_unknown_not_safe():
    for env in ({"DOCS_BUCKET": "elsewhere"}, {"DB_HOST": "x.abc.us-west-2.rds.amazonaws.com"}, {"REDIS_HOST": "c:6379"}):
        stores = facts("", env).stores
        assert [s.state for s in stores.values()] == ["unknown"], env


def test_a_store_type_that_is_not_judged_is_unknown():
    tf = 'resource "aws_rds_cluster" "a" {\n  cluster_identifier = "ledger"\n}\n'
    assert facts(tf, {"DB_HOST": "ledger.data.internal"}).stores["ledger"].state == "unknown"


def test_a_volume_in_the_cluster_is_unknown():
    manifest = deployment().replace("kind: Deployment", "kind: StatefulSet") + (
        "  volumeClaimTemplates:\n    - metadata: {name: data}\n"
    )
    assert facts("", manifests=manifest).stores["app/data volume"].state == "unknown"


def test_a_global_table_survives_and_point_in_time_recovery_does_not():
    tf = 'resource "aws_dynamodb_table" "t" {{\n  name = "events"\n  {}\n}}\n'
    env = {"EVENTS_TABLE": "events"}
    assert facts(tf.format('replica {\n region_name = "us-east-2"\n }'), env).stores["events"].state == "copied"
    lost = facts(tf.format("point_in_time_recovery {\n enabled = true\n }"), env).stores["events"]
    assert lost.state == "lost" and "same region" in lost.reason
