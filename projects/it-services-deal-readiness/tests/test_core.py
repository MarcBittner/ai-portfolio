import copy

from fastapi.testclient import TestClient

from dealready.api import app
from dealready.data import SAMPLES
from dealready.engine import assess

client = TestClient(app)


def test_unproven_add_back_is_not_counted():
    c = copy.deepcopy(SAMPLES["msp"])
    r = assess(c)
    assert r["adjusted_ebitda"] == 3_100_000 + 420_000 + 160_000
    assert r["rejected"] == 250_000
    c["add_backs"][2]["evidence"] = True
    assert assess(c)["value_low"] > r["value_low"]


def test_risk_lowers_value_and_sets_verdict():
    c = copy.deepcopy(SAMPLES["msp"])
    with_risks = assess(c)
    c["risks"] = []
    clean = assess(c)
    assert clean["multiple"] > with_risks["multiple"]
    assert clean["verdict"] == "Ready to market"
    assert with_risks["verdict"] == "Fix first, then market"


def test_every_sample_through_the_api():
    for c in SAMPLES.values():
        r = client.post("/api/assess", json=c)
        assert r.status_code == 200, r.text
        assert 0 < r.json()["value_low"] < r.json()["value_high"]


def test_wrong_input_names_the_field():
    c = copy.deepcopy(SAMPLES["msp"])
    c["top_customers"] = [99_000_000]
    r = client.post("/api/assess", json=c)
    assert r.status_code == 422 and r.json()["detail"].startswith("top_customers")
