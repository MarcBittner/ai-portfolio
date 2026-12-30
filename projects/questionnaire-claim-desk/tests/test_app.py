from fastapi.testclient import TestClient

from claimcheck.api import app

client = TestClient(app)


def review(product, *actions):
    r = client.post("/api/review", json={"product": product, "actions": list(actions)})
    assert r.status_code == 200
    return r.json()


def row(d, cid):
    return next(r for r in d["rows"] if r["id"] == cid)


def check(cid):
    return {"control": cid, "kind": "check"}


def accept(cid, role, days):
    return {"control": cid, "kind": "accept", "role": role, "days": days}


def test_stale_or_other_product_evidence_is_never_sent_as_yes():
    d = review("giving")
    assert row(d, "restore")["state"] == "stale"
    assert row(d, "mfa")["state"] == "uncovered"
    assert row(review("records"), "mfa")["state"] == "proven"
    assert all(not r["send"].startswith("Yes") for r in d["rows"] if r["state"] != "proven")


def test_running_the_check_can_prove_the_answer_or_expose_a_gap():
    d = review("giving", check("restore"), check("mfa"))
    assert row(d, "restore")["send"].startswith("Yes")
    assert row(d, "mfa")["state"] == "failing"


def test_only_the_business_owner_accepts_and_the_answer_stays_no():
    refused = review("giving", accept("vulns", "security", 30))
    assert "business owner" in refused["refusal"]["why"]
    assert row(refused, "vulns")["accepted_until"] is None
    taken = review("giving", accept("vulns", "owner", 30))
    assert taken["refusal"] is None
    assert row(taken, "vulns")["accepted_until"] == "2027-01-29"
    assert row(taken, "vulns")["send"].startswith("No.")
    assert taken["totals"]["undecided"] == refused["totals"]["undecided"] - 1


def test_a_high_risk_cannot_be_accepted_longer_than_90_days():
    assert review("aid", accept("vulns", "owner", 90))["refusal"] is None
    assert "at most 90 days" in review("aid", accept("vulns", "owner", 91))["refusal"]["why"]


def test_an_unchecked_item_cannot_be_accepted():
    assert "Run the check first" in review("aid", accept("restore", "owner", 30))["refusal"]["why"]


def test_wrong_input_names_the_field():
    r = client.post("/api/review", json={"product": "payroll"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][-1] == "product"
