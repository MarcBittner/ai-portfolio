from fastapi.testclient import TestClient

from bwrchange.app import app

client = TestClient(app)


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "change impact review" in client.get("/").text


def test_every_package_reviews_over_the_api():
    for package in client.get("/api/packages").json()["packages"]:
        assert client.post("/api/review", json=package["design"]).status_code == 200


def test_record_names_the_package_and_what_failed():
    design = client.get("/api/packages").json()["packages"][1]["design"]
    text = client.post("/api/record", json=design).text
    assert text.startswith("# Design change review: CP-102")
    assert "Card 1 (stuck): defeats scram" in text


def test_bad_design_is_rejected():
    assert client.post("/api/review", json={"cards": {"A1": "x"}}).status_code == 422
    assert client.post("/api/review", json={"filter_ms": -1}).status_code == 422
