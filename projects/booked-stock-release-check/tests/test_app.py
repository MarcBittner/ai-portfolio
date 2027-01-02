from fastapi.testclient import TestClient

from stockcheck.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Will Saturday's release book the right stock?" in client.get("/").text


def test_each_choice_runs_and_one_visitor_does_not_change_another():
    first = client.post("/api/run", json={"choice": "go"}).json()
    client.post("/api/run", json={"choice": "units"})
    assert client.post("/api/run", json={"choice": "go"}).json() == first


def test_only_the_three_choices_are_accepted():
    assert client.post("/api/run", json={"choice": "all"}).status_code == 422
    assert client.post("/api/run", json={"choice": 4}).status_code == 422


def test_no_internal_value_reaches_the_visible_text():
    for choice in ("go", "out", "units"):
        result = client.post("/api/run", json={"choice": choice}).json()
        text = " ".join([result["verdict"], result["also"], *(c["line"] for c in result["changes"])])
        assert "None" not in text and "null" not in text and "undefined" not in text


def test_the_count_gives_both_figures_for_each_way():
    first = client.get("/api/count").json()["first"]
    assert first["releases"] == 60
    for way in first["ways"]:
        assert 0 <= way["faulty_let_through"] <= first["faulty"] and 0 <= way["good_stopped"] <= first["good"]
