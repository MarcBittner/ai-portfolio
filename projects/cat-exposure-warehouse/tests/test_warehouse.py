import pytest
from fastapi.testclient import TestClient

from catwarehouse.app import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with TestClient(create_app(tmp_path_factory.mktemp("warehouse"))) as c:
        yield c


def load(client, delivery, hold=False):
    response = client.post("/api/load", json={"delivery": delivery, "hold": hold})
    assert response.status_code == 200
    return response.json()


def test_clean_month_is_published(client):
    state = client.get("/api/state").json()
    assert state["published"]["label"] == "May month end"
    assert state["runs"][0]["tests_passed"] == state["runs"][0]["tests_total"] == 10


def test_bad_delivery_leaves_published_numbers_alone(client):
    before = client.get("/api/state").json()
    after = load(client, "june")
    run = after["runs"][-1]
    assert not run["published"]
    assert after["report"] == before["report"]
    assert {f["test"] for f in run["failures"]} == {
        "unique_int_policies_policy_id",
        "not_null_int_policies_insured_value",
        "not_null_int_policies_state",
        "relationships_int_claims_policy_id__policy_id__ref_int_policies_",
        "claim_loss_date_inside_policy_term",
    }
    reasons = {h["reason"] for h in run["held"]}
    assert {"sent twice", "no insured value", "state not recognised", "no matching policy",
            "loss date outside the policy term"} <= reasons


def test_holding_bad_rows_publishes_and_reports_them(client):
    state = load(client, "june", hold=True)
    run = state["runs"][-1]
    assert run["published"] and run["tests_passed"] == 10
    assert state["published"]["held"] == len(run["held"]) > 0


def test_cut_off_file_stays_blocked_even_when_rows_are_held(client):
    run = load(client, "june_short", hold=True)["runs"][-1]
    assert not run["published"]
    failed = {f["test"]: f for f in run["failures"]}
    row = failed["premium_ties_to_feed_control_totals"]["sample"][0]
    assert row["source_system"] == "program partner"
    assert float(row["received"]) < float(row["declared"])


def test_reinsurance_split_adds_back_to_gross(client):
    client.post("/api/reset")
    for zone in client.get("/api/state").json()["report"]["zones"]:
        assert zone["ceded_to_reinsurers"] + zone["net_retained"] == pytest.approx(zone["gross_loss"])


def test_lineage_and_unknown_delivery(client):
    names = [n["name"] for n in client.get("/api/lineage").json()]
    assert "rpt_zone_accumulation" in names
    assert client.post("/api/load", json={"delivery": "july"}).status_code == 404
