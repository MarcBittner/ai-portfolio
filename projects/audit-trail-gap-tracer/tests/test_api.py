from fastapi.testclient import TestClient

from auditpath.main import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Reset sample data" in client.get("/").text


def test_trace_sample_and_apply():
    first = client.post("/api/trace", json={}).json()
    assert first["verdict"]["ready"] is False
    ids = [i["id"] for i in first["backlog"]]
    done = client.post("/api/trace", json={"applied": ids}).json()
    assert done["verdict"]["ready"] is True
    assert "## Decision" in done["record"]
    assert client.post("/api/trace", json={}).json()["verdict"]["ready"] is False  # nothing is kept


def test_refusals_are_422_or_413_never_500():
    for body in ({"plan": {"a": 1}}, {"required_days": 0}, {"sample": "nope"}, {"capacity": "x"}):
        assert client.post("/api/trace", json=body).status_code == 422, body
    assert client.post("/api/trace", content=b"{oops", headers={"content-type": "application/json"}
                       ).status_code == 422
    assert client.post("/api/trace", content=b"[" * 100_000, headers={"content-type": "application/json"}
                       ).status_code == 422
    big = b'{"plan": "' + b"x" * 3_000_000 + b'"}'
    assert client.post("/api/trace", content=big, headers={"content-type": "application/json"}
                       ).status_code == 413


def test_a_wrong_number_is_named_as_on_the_screen():
    for field, label in (("required_days", "Retention required"), ("window_day", "Day of audit window"),
                         ("capacity", "Squad engineer-days")):
        answer = client.post("/api/trace", json={field: None})
        assert answer.status_code == 422 and answer.json()["error"].startswith(label)
