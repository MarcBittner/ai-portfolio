from fastapi.testclient import TestClient

from mondaysetup.api import app

client = TestClient(app)


def post(body):
    return client.post("/api/setup", json=body)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Set this client up" in client.get("/").text


def test_five_proposals_and_one_result_each():
    items = client.get("/api/proposals").json()["proposals"]
    assert len(items) == 5
    for item in items:
        result = post({"proposal": item["id"]}).json()
        assert result["count"]["wrong"] == 0 and result["headline"]


def test_one_visitor_does_not_change_what_another_sees():
    first = post({"proposal": "d1-food-bank"}).json()
    post({"proposal": "d1-food-bank", "change": {"monthly_fee": "5000"}})
    assert post({"proposal": "d1-food-bank"}).json() == first


def test_bad_input_is_explained_and_limited():
    assert post({"proposal": "p01"}).status_code == 422
    assert post({"proposal": "d1-food-bank", "change": {"start_date": "x" * 500}}).status_code == 422
    for fee in ("NaN", "Infinity", "-5"):
        bad = post({"proposal": "d1-food-bank", "change": {"monthly_fee": fee}})
        assert bad.status_code == 422 and "monthly fee" in bad.json()["detail"]
    two = post({"proposal": "d1-food-bank", "change": {"monthly_fee": "500", "start_date": "2027-02-01"}})
    assert two.json()["detail"] == "Change one fact at a time."
