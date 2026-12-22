import pytest
from fastapi.testclient import TestClient

from rentfeed import api, db, normalize, pipeline, scale
from rentfeed.normalize import Reject

client = TestClient(api.app)


@pytest.fixture()
def store():
    return db.Store()


@pytest.mark.parametrize(
    "raw,cents", [("$2,450.00", 245000), ("1.895,00", 189500), ("1250", 125000)]
)
def test_rent_parsing(raw, cents):
    assert normalize.rent_cents_from_text(raw) == cents


@pytest.mark.parametrize("raw,out", [("0101", "101"), ("A-4", "A4"), ("12", "12")])
def test_unit_ids_match_across_vendors(raw, out):
    assert normalize.unit_id(raw) == out


def test_bad_date_is_a_reject_not_a_crash():
    with pytest.raises(Reject) as e:
        normalize.as_of("13/45/2026")
    assert e.value.code == "bad_date"


def test_rerun_is_idempotent(store):
    first = pipeline.run(store, "a")
    again = pipeline.run(store, "a")
    assert first["inserted"] == 6 and first["rejected"] == 2
    assert again["inserted"] == 0 and again["unchanged"] == 6
    assert store.q("SELECT COUNT(*) AS n FROM units")[0]["n"] == 6


def test_newer_feed_wins_and_older_is_skipped(store):
    pipeline.run(store, "a")
    assert pipeline.run(store, "b")["updated"] >= 1
    pipeline.run(store, "c")
    row = store.q("SELECT rent_cents, source FROM units WHERE property='HRB' AND unit='102'")[0]
    assert row == {"rent_cents": 201000, "source": "c"}
    assert pipeline.run(store, "a")["stale"] >= 1


def test_rejects_are_recorded_with_reason(store):
    pipeline.run(store, "b")
    codes = {r["code"] for r in store.q("SELECT code FROM rejects")}
    assert codes == {"bad_rent", "unknown_property"}


def test_graphql_and_rest():
    client.post("/api/reset")
    for f in "abc":
        assert client.post(f"/api/ingest/{f}").status_code == 200
    r = client.post(
        "/graphql", json={"query": "{ properties { code unitsTotal occupancy } }"}
    ).json()
    assert {p["code"] for p in r["data"]["properties"]} == {"HRB", "ELM", "MKT"}
    assert client.get("/health").json() == {"ok": True}
    assert client.post("/api/ingest/zzz").status_code == 404


def test_index_changes_the_plan(store):
    scale.seed(store, 5000)
    without = scale.query(store, False)
    with_ix = scale.query(store, True)
    assert any("SCAN" in p for p in without["plan"])
    assert any("idx_units_status_rent" in p for p in with_ix["plan"])
    assert without["returned"] == with_ix["returned"]


def test_plan_follows_the_index_after_it_has_been_used():
    store = db.Store()
    scale.seed(store, 5000)
    for indexed in (False, True, False, True):
        plan = " ".join(scale.query(store, indexed)["plan"])
        assert ("idx_units_status_rent" in plan) is indexed, (indexed, plan)
