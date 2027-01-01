import json

from fastapi.testclient import TestClient

from clocktimer.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "When do we switch to backup?" in client.get("/").text


def test_first_view_knows_nothing_after_812():
    first = client.get("/api/evening").json()
    assert max(t for t, _ in first["readings"]) <= 720
    assert first["default"] == "break"
    assert [c["id"] for c in first["choices"]] == ["now", "break", "halftime"]
    assert first["last_safe"] and first["last_safe_s"] < first["choices"][2]["t"]
    assert first["count"]["scored_on"] == 100


def test_press_and_report():
    for when in ("now", "break", "halftime"):
        r = client.post("/api/switch", json={"when": when})
        assert r.status_code == 200
        body = r.json()
        assert len(body["report"]) <= 8
        text = json.dumps({k: body[k] for k in ("sentence", "report", "checks")})
        assert "None" not in text.replace("None missing", "") and "undefined" not in text
        assert "engineering lead on duty" in "\n".join(body["report"])


def test_bad_input_is_refused():
    for bad in ({}, {"when": "tomorrow"}, {"when": "x" * 10_000}, {"when": ["now"]}):
        assert client.post("/api/switch", json=bad).status_code == 422
