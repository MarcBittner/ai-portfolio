from fastapi.testclient import TestClient

from supplyledger.api import app
from supplyledger.feed import FINALITY, build
from supplyledger.ledger import Ledger, naive_supply, reconcile
from supplyledger.service import FIELDS, State


def ingest(**flags):
    ledger, feed = Ledger(), build(**flags)
    for m in feed.messages:
        ledger.ingest(m)
    return ledger, feed


def test_robust_ledger_matches_onchain_under_every_fault():
    ledger, feed = ingest()
    assert all(r["ok"] for r in reconcile(ledger, feed))
    assert ledger.holders()


def test_naive_pipeline_drifts_on_each_fault_alone():
    for flag in ("replays", "reorgs"):
        flags = {"replays": False, "reorgs": False, "late": False, flag: True}
        feed = build(**flags)
        assert naive_supply(feed) != feed.truth_supply, flag


def test_replays_are_ignored_not_double_counted():
    ledger, feed = ingest(reorgs=False, late=False)
    assert ledger.outcomes["duplicate_ignored"] == feed.injected["replayed_events"] > 0
    assert all(r["ok"] for r in reconcile(ledger, feed))


def test_reorg_orphans_only_unfinalized_ghosts():
    ledger, feed = ingest(replays=False, late=False)
    assert ledger.outcomes["orphaned_by_reorg"] == feed.injected["reorged_out_events"] > 0


def test_late_events_backfill_and_restate():
    ledger, feed = ingest(replays=False, reorgs=False)
    assert ledger.outcomes["late_backfilled"] == feed.injected["late_events"] > 0
    assert sum(ledger.restated().values()) == feed.injected["late_events"]


def test_unreconciled_when_late_data_is_missing():
    ledger, feed = Ledger(), build(replays=False, reorgs=False)
    for m in feed.messages[: -feed.injected["late_events"]]:
        ledger.ingest(m)
    assert not all(r["ok"] for r in reconcile(ledger, feed))


def test_quality_tests_and_alerts():
    s = State().summary
    assert all(t["ok"] for t in s["tests"])
    assert s["alerts"] == ["solana: 4 blocks behind tip, target 2"]


def test_v1_contract_is_a_subset_of_v2():
    assert set(FIELDS["v1"]["supply"]) < set(FIELDS["v2"]["supply"])
    c = TestClient(app)
    v1, v2 = c.get("/v1/supply").json()["data"][0], c.get("/v2/supply").json()["data"][0]
    assert list(v1) == FIELDS["v1"]["supply"]
    assert all(v2[k] == v1[k] for k in v1)
    assert c.get("/v1/holders?chain=nope").status_code == 404


def test_run_endpoint_flags():
    c = TestClient(app)
    r = c.post("/api/run", json={"replays": False, "reorgs": False, "late": False}).json()
    assert r["injected"] == {"replayed_events": 0, "reorged_out_events": 0, "late_events": 0}
    assert all(x["naive_diff"] == 0 for x in r["reconciliation"])
    assert c.get("/health").json() == {"ok": True}
