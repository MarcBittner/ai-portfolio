from fastapi.testclient import TestClient

from attackbench.app import app

PATIENT = {"age": 70, "admissions_12m": 1, "er_visits_12m": 1, "chronic_conditions": 3, "a1c": 7,
           "systolic_bp": 140, "medications": 6, "missed_visits": 1, "falls": 0}
client = TestClient(app)


def test_page_health_and_unknown_control():
    assert client.get("/health").json() == {"status": "ok"}
    assert "can the model be attacked" in client.get("/").text
    assert client.get("/api/bench?controls=nope").status_code == 422


def test_revoking_the_alerted_key_stops_it():
    client.post("/api/reset")
    alerts = [k for k in client.get("/api/incident").json()["keys"] if k["alert"]]
    assert [k["key"] for k in alerts] == ["vendor-sandbox"]
    headers = {"X-API-Key": "vendor-sandbox"}
    assert client.post("/api/score", json=PATIENT, headers=headers).json()["band"] in {"high", "not high"}
    assert "vendor-sandbox" in client.post("/api/incident/vendor-sandbox/revoke").json()["record"]
    assert client.post("/api/score", json=PATIENT, headers=headers).status_code == 403
    assert client.post("/api/incident/care-team-app/revoke").status_code == 404


def test_daily_limit():
    client.post("/api/reset")
    codes = [client.post("/api/score", json=PATIENT, headers={"X-API-Key": "k"}).status_code for _ in range(101)]
    assert codes[-2:] == [200, 429]
