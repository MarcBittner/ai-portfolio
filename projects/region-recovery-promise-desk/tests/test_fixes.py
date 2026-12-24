from itertools import combinations
from pathlib import Path

import pytest
from helpers import BASE_SETTINGS, PROVIDERS, bucket, copy_rule, deployment

from promisedesk.fixes import Patch, applied, options
from promisedesk.planner import Planner
from promisedesk.verdict import check

SAMPLE = Path(__file__).parents[1] / "src/promisedesk/sample"
FILES = [(SAMPLE / name).read_text() for name in ("main.tf", "manifests.yaml", "recovery.yaml")]


def seen(facts):
    stores = {n: (s.state, s.method, s.loss, s.condition) for n, s in facts.stores.items()}
    return (
        stores,
        facts.secrets,
        facts.images,
        facts.edits,
        (facts.cluster, facts.network or facts.cluster, facts.state_kept, facts.certificates),
        {k: v for k, v in facts.conditions.items() if v},
    )


def written(files, fixes, result=None):
    result = result or check(*files)
    patch = Patch(result, files[1], files[2])
    for fix in fixes:
        fix.write(patch)
    return [patch.terraform(), patch.manifests, patch.recovery]


def outcomes(result):
    return [(o.verdict, o.minutes, o.loss) for o in result.promises]


def prove(files, fixes, result):
    """The files, once changed, must say what the model predicted."""
    again = check(*written(files, fixes, result))
    assert seen(again.facts) == seen(applied(result.facts, fixes)), [f.id for f in fixes]
    return again


SAMPLE_FIXES = [f.id for f in options(check(*FILES), FILES[1])]


def test_the_sample_offers_a_change_for_every_gap():
    assert set(SAMPLE_FIXES) == {
        "logs-dispatch-db", "replica-dispatch-db", "bucket-demohaul-delivery-documents", "tag-billing-db",
        "logs-billing-db", "replica-billing-db", "state", "secrets", "images", "manifests", "cluster", "certificate",
    }  # fmt: skip


@pytest.mark.parametrize("wanted", SAMPLE_FIXES)
def test_each_change_reads_back_as_predicted(wanted):
    result = check(*FILES)
    prove(FILES, [f for f in options(result, FILES[1]) if f.id == wanted], result)


def test_pairs_of_changes_read_back_as_predicted():
    result = check(*FILES)
    for a, b in combinations(options(result, FILES[1]), 2):
        if a.group != b.group:
            prove(FILES, [a, b], result)


BARE = (
    """
provider "aws" {
  region = "us-west-2"
}
resource "aws_iam_role" "r" { assume_role_policy = "{}" }
resource "aws_eks_cluster" "main" {
  name     = "main"
  role_arn = aws_iam_role.r.arn
  vpc_config {
    subnet_ids = ["subnet-1", "subnet-2"]
  }
}
resource "aws_eks_node_group" "main" {
  cluster_name  = "main"
  node_role_arn = aws_iam_role.r.arn
  subnet_ids    = ["subnet-1", "subnet-2"]
  scaling_config {
    desired_size = 3
    max_size     = 6
    min_size     = 3
  }
}
resource "aws_db_instance" "main" {
  identifier              = "main-db"
  instance_class          = "db.t4g.medium"
  backup_retention_period = 7
  storage_encrypted       = true
}
resource "aws_s3_bucket" "docs" { bucket = "docs" }
resource "aws_s3_bucket_server_side_encryption_configuration" "docs" {
  bucket = aws_s3_bucket.docs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}
""",
    deployment(
        image="111122223333.dkr.ecr.us-west-2.amazonaws.com/app:1", env={"DB_HOST": "main-db.x", "DOCS_BUCKET": "docs"}
    ),
    BASE_SETTINGS + "copied_older_data: {other: done}\n",
)


def test_files_without_any_recovery_region_get_the_missing_ground_too():
    result = check(*BARE)
    fixes = [f for f in options(result, BARE[1]) if not f.id.startswith("logs")]
    assert {f.id for f in fixes} == {"replica-main-db", "bucket-docs", "images", "manifests", "cluster"}
    again = prove(BARE, fixes, result)
    text = again.estate.text
    assert text.count('alias  = "recovery"') == 1 and text.count('"aws_kms_key"') == 1
    assert text.count('"aws_vpc"') == 1
    assert again.settings.copied_older_data == {"other": "done", "docs": "planned", "images": "planned"}
    assert again.promises[0].verdict == "kept"


def test_a_rule_with_a_filter_is_left_to_a_person():
    assert bucket(copy_rule('filter {\n prefix = "2026/"\n }')).state == "lost"
    source = BARE[0] + copy_rule('filter {\n prefix = "2026/"\n }', target='"arn:aws:s3:::x"')
    result = check(source, BARE[1], BARE[2])
    assert not any(f.id.startswith("bucket") for f in options(result, BARE[1]))


def test_an_rds_address_in_a_manifest_keeps_its_manual_edit():
    manifests = deployment(env={"DB_HOST": "main-db.abc.us-west-2.rds.amazonaws.com", "AWS_REGION": "us-west-2"})
    result = check(BARE[0], manifests, BARE[2])
    fix = next((f for f in options(result, manifests) if f.id == "manifests"), None)
    assert result.facts.edits == {"Deployment/app"} and fix is None


# ---------------------------------------------------------------- planner


def sample_planner(recovery=FILES[2], people=2):
    result = check(FILES[0], FILES[1], recovery, people)
    return Planner(result, options(result, FILES[1]), people)


@pytest.fixture(scope="module")
def planner():
    return sample_planner()


def brute(planner, days, usd):
    return max(c.value for c in planner.known.values() if c.days <= days and c.usd <= usd)


def test_the_plan_stays_inside_the_budget_and_nothing_inside_is_better(planner):
    for days, usd in ((0, 0), (2, 100), (4, 1500), (6, 1500), (20, 300), (20, 9000)):
        plan = planner.plan(days, usd)
        assert plan.best.days <= days and plan.best.usd <= usd
        assert plan.best.value == brute(planner, days, usd)
    assert planner.plan(0, 0).best.fixes == ()


def test_saving_data_comes_before_contract_value(planner):
    # One day of work and no money for a replica: rescue what would be gone for good.
    ids = {f.id for f in planner.plan(1.25, 200).best.fixes}
    assert ids == {"bucket-demohaul-delivery-documents", "tag-billing-db"}


def test_every_funded_change_is_needed(planner):
    plan = planner.plan(20, 9000)
    for fix in plan.best.fixes:
        assert plan.without[fix.id].value < plan.best.value, fix.id


def test_the_funded_plan_holds_after_it_is_written_into_the_files(planner):
    result = check(*FILES)
    plan = planner.plan(6, 1500)
    again = prove(FILES, list(plan.best.fixes), result)
    assert outcomes(again) == [(o.verdict, o.minutes, o.loss) for o in plan.best.outcomes]


def test_the_search_for_large_estates_agrees_with_trying_everything(planner, monkeypatch):
    monkeypatch.setattr("promisedesk.planner.EXACT_LIMIT", 1)
    fast = sample_planner()
    assert not fast.exact and len(fast.known) < len(planner.known)
    assert fast.plan(20, 9000).best.value == planner.plan(20, 9000).best.value
    assert fast.plan(20, 9000).best.usd == planner.plan(20, 9000).best.usd


def test_a_tighter_promise_changes_what_to_fund(planner):
    assert "cluster" not in {f.id for f in planner.plan(20, 9000).best.fixes}
    tight = FILES[2].replace("back_within: 4h", "back_within: 2h")
    assert "cluster" in {f.id for f in sample_planner(tight).plan(20, 9000).best.fixes}


def test_nothing_to_fund_when_every_promise_holds():
    result = check(PROVIDERS + 'resource "aws_vpc" "a" {}\n', deployment(), BASE_SETTINGS.replace("4h", "30h"))
    plan = Planner(result, options(result, deployment()), 1).plan(5, 100)
    assert plan.best.fixes == () and plan.next_up is None
