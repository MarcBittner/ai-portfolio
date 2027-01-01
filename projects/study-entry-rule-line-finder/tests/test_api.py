from fastapi.testclient import TestClient

from linefinder.api import app

client = TestClient(app)


def post(**body):
    return client.post("/api/check", json=body)


def verdict(body, pid):
    return next(r["verdict"] for r in body["results"] if r["id"] == pid)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "record entry" in client.get("/").text


def test_the_tour_works_an_answer_moves_patient_44_and_a_rule_change_moves_others():
    first = post().json()
    assert verdict(first, "P-44") == "nurse" and first["moved"] == []
    answer = {"patient": "P-44", "rule": "glp1", "choice": "stopped", "date": "2026-06-15"}
    second = post(answers=[answer]).json()
    assert verdict(second, "P-44") == "fits"
    third = post(answers=[answer], rules={"hba1c_days": 180}).json()
    assert len(third["moved"]) > 1 and all(m["because"] for m in third["moved"])
    # One visitor's change is not kept for the next.
    assert post().json() == first


def test_bad_input_is_refused_with_a_reason():
    for body in ({"rules": {"age_min": 80, "age_max": 50}}, {"rules": {"hba1c_days": 0}}, {"rules": {"x": 1}},
                 {"answers": [{"patient": "P-99", "rule": "mi", "choice": "none"}]},
                 {"answers": [{"patient": "P-01", "rule": "glp1", "choice": "stopped"}]},
                 {"answers": [{"patient": "P-01", "rule": "mi", "choice": "had", "date": "2027-03-01"}]},
                 {"answers": [{"patient": "P-01", "rule": "mi", "choice": "had", "date": "soon"}]},
                 {"answers": [{"patient": "P-01", "rule": "ldl", "choice": "value", "value": 3, "unit": "g/L"}]}):
        response = client.post("/api/check", json=body)
        assert response.status_code == 422, body
        assert response.json()["detail"][0]["msg"]
