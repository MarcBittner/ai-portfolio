import pytest
from crm_sync.sources import HubSpot, RateLimit, Salesforce
from crm_sync.sync import canon_domain, run_sync
from crm_sync.warehouse import connect, run_select


@pytest.fixture
def db():
    return connect()


def count(db, sql):
    return db.execute(sql).fetchone()[0]


def test_full_sync_pages_and_matches_accounts_across_crms(db):
    out = run_sync(db, Salesforce(), HubSpot(), full=True)
    assert out["salesforce"]["pages"] == 3 and out["hubspot"]["pages"] == 5
    assert count(db, "SELECT COUNT(*) FROM deals WHERE source='hubspot'") == 450
    both = run_select(db, "SELECT COUNT(*) FROM (SELECT account_id FROM deals GROUP BY account_id HAVING COUNT(DISTINCT source)=2)")
    assert both["rows"][0][0] > 0
    assert out["accounts_total"] <= 24


def test_upper_case_account_name_resolves_to_same_domain():
    assert canon_domain("ACME ROBOTICS") == canon_domain("Acme Robotics")


def test_incremental_sync_fetches_only_changed_rows(db):
    sf, hs = Salesforce(), HubSpot()
    run_sync(db, sf, hs, full=True)
    sf.touch(5)
    hs.touch(3)
    out = run_sync(db, sf, hs, full=False)
    assert (out["salesforce"]["fetched"], out["salesforce"]["updated"], out["salesforce"]["inserted"]) == (5, 5, 0)
    assert out["hubspot"]["fetched"] == 3


def test_rate_limit_is_retried_and_reported(db):
    sf, hs = Salesforce(limit=RateLimit(every=2)), HubSpot()
    out = run_sync(db, sf, hs, full=True)
    assert out["salesforce"]["throttled"] >= 1 and out["salesforce"]["fetched"] == 600


def test_permanent_throttle_fails_one_source_not_the_other(db):
    out = run_sync(db, Salesforce(limit=RateLimit(every=1)), HubSpot(), full=True)
    assert "error" in out["salesforce"] and out["hubspot"]["fetched"] == 450


def test_hubspot_empty_amount_is_null_not_zero(db):
    run_sync(db, Salesforce(), HubSpot(), full=True)
    assert count(db, "SELECT COUNT(*) FROM deals WHERE source='hubspot' AND amount IS NULL") > 0
    assert count(db, "SELECT COUNT(*) FROM deals WHERE amount = 0") == 0


def test_console_is_read_only_and_runs_over_300k_rows(db):
    assert run_select(db, "SELECT COUNT(*) FROM activity")["rows"][0][0] == 300_000
    for bad in ("DELETE FROM deals", "SELECT 1; DROP TABLE deals", "WITH x AS (SELECT 1) INSERT INTO deals SELECT 1"):
        with pytest.raises(ValueError):
            run_select(db, bad)
