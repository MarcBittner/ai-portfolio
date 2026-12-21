from pathlib import Path

import pytest

from terraform_modules_state_org_planner import data, model, render

REPO = Path(__file__).resolve().parents[1]


def test_seed_defaults_and_findings_order():
    cfg = data.seed()
    assert cfg["account_model"] == "shared-account"
    kinds = [f["kind"] for f in model.findings(cfg)]
    assert len(kinds) == 8
    assert model.metrics(cfg)["guardrails_ok"] == 0


def test_convergence_clears_all_findings():
    fixed = model.convergence(data.seed())
    assert model.findings(fixed) == []
    assert model.metrics(fixed)["guardrails_ok"] == 8
    assert model.state(fixed)["key"] == "accounts/telemetry-ingest-prod/prod/service.tfstate"
    assert fixed["account_model"] == "per-env-accounts"


def test_only_the_direct_prod_move_is_blocked():
    cfg = data.seed()
    for f in model.findings(cfg):
        assert f["blast"]["blocked"] is (f["id"] == "account:move-prod-now")
        if f.get("alternative"):
            assert not f["alternative"]["blast"]["blocked"]


def test_shared_account_without_prod_has_no_isolation_finding():
    cfg = data.seed({"environments": ["dev", "staging"]})
    assert "account_isolation" not in [f["kind"] for f in model.findings(cfg)]
    assert len(model.findings(cfg)) == 7


def test_account_factory_scales_per_environments():
    shared = data.seed({"extra_services": 2})
    per_env = data.seed({"extra_services": 2, "account_model": "per-env-accounts"})
    assert len(model.accounts(shared)) == 5 + 3
    assert len(model.accounts(per_env)) == 5 + 9
    assert any(a["name"] == "telemetry-ingest-3-prod" and a["ou"] == data.PROD_OU
               for a in model.accounts(per_env))
    rows = model.scale(per_env)
    assert rows[0]["services"] == 1 and rows[-1]["services"] == 4
    assert rows[-1]["accounts"] == 5 + 12


def test_render_backend_reflects_lock_and_encryption():
    cfg = data.seed({"account_model": "per-env-accounts", "state_location": "workload-accounts",
                     "state_encryption": "aws:kms", "state_lock": "dynamodb"})
    files = {f["path"]: f["content"] for f in render.render(cfg)}
    versions = files["accounts/telemetry-ingest-prod/prod/versions.tf"]
    assert 'bucket       = "tfstate-telemetry-ingest-prod"' in versions
    assert 'key          = "accounts/telemetry-ingest-prod/prod/service.tfstate"' in versions
    assert 'kms_key_id   = "alias/terraform-state"' in versions
    assert 'dynamodb_table = "tfstate-lock"' in versions
    assert "use_lockfile" not in versions
    assert 'parent_id = var.parent_ou_id  # Workloads/Prod' in files["org/account-factory/telemetry-ingest-prod.tf"]


def test_validate_rejects_bad_inputs():
    for bad in ({"service": "X"}, {"environments": []}, {"environments": ["qa"]},
                {"region": "mars-1"}, {"data_class": "secret"}, {"extra_services": 9}):
        with pytest.raises(data.ConfigError):
            data.seed(bad)


def test_reference_terraform_files_are_present_and_consistent():
    files = sorted((REPO / "terraform").rglob("*.tf"))
    assert len(files) == 4
    text = "\n".join(p.read_text() for p in files)
    for needle in ('backend "s3"', "use_lockfile", "aws_organizations_account", "aws_s3_bucket",
                   "aws_kms_key", "aws_s3_bucket_public_access_block", "aws_iam_role_policy"):
        assert needle in text
    for p in files:
        s = p.read_text()
        assert s.count("{") == s.count("}"), p
