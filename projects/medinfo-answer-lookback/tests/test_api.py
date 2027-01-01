import time

import pytest
from fastapi.testclient import TestClient

from lookback.main import app

client = TestClient(app, raise_server_exceptions=False)
KEY = "not_in_force:SR-014"


def test_first_screen_data():
    d = client.get("/api/desk").json()
    assert d["queue"][0] == "MI-2221" and len(d["conversations"]) == 24 and len(d["deviations"]) == 3
    assert client.get("/api/desk?limit=never").status_code == 422
    assert client.get("/health").json() == {"status": "ok"}


def test_guided_path_over_http():
    wrong = [c["id"] for c in client.get(f"/api/deviations/{KEY}").json()["wrong"]]
    decisions = {"handed_over": ["MI-2221"], "corrected": wrong, "fix": "delete_old"}
    assert not client.post(f"/api/deviations/{KEY}/replay/delete_old", json={}).json()["passes"]
    refused = client.post(f"/api/deviations/{KEY}/close", json=decisions).json()
    assert refused["record"] is None and "Canada" in refused["blockers"][0]
    closed = client.post(f"/api/deviations/{KEY}/close", json={**decisions, "fix": "in_force"}).json()
    assert closed["blockers"] == [] and closed["record"].startswith("DEVIATION RECORD")


def test_wrong_input_gets_a_plain_refusal():
    assert client.get("/api/deviations/nothing").status_code == 404
    assert client.get("/api/deviations/gap:SR-999").status_code == 404
    assert client.post(f"/api/deviations/{KEY}/replay/prayer", json={}).status_code == 404
    assert client.post("/api/check", json={}).status_code == 422
    assert client.post("/api/check", json={"answer": "x" * 4001}).status_code == 422
    assert client.post(f"/api/deviations/{KEY}/close", json={"answer_set_aside": {"MI-2216": "no"}}).status_code == 422


def test_own_case_changes_with_country_and_with_own_text():
    case = {"question": "Which dose after Grade 3 diarrhoea?", "answer": "Restart at 120 mg once daily."}
    assert client.post("/api/check", json={**case, "country": "US"}).json()["check"]["verdict"] == "wrong"
    assert client.post("/api/check", json={**case, "country": "CA"}).json()["check"]["verdict"] == "right"
    own = {"question": "How often is Examplin given?", "answer": "Examplin is given every 2 weeks.",
           "approved_text": "Examplin is given by infusion every 3 weeks.\nDo not freeze."}
    out = client.post("/api/check", json=own).json()
    assert out["check"]["verdict"] == "wrong" and out["check"]["claims"][0]["source"] == "Your text"
    assert client.post("/api/check", json={**case, "day": "2020-01-01"}).json()["check"]["verdict"] == "not_in_text"


@pytest.mark.parametrize("text", ["a " * 2000, "1 mg " * 800, "my " * 1300, "tablet " * 570, "Grade 1 or " * 360,
                                  "one hundred and " * 250, "no rash, " * 440, "x. Y" * 1000, "\u0000\ud7ff" * 1000, "…" * 4000])
def test_long_and_odd_text_is_answered_quickly(text):
    start = time.perf_counter()
    r = client.post("/api/check", json={"question": text[:4000], "answer": text[:4000], "approved_text": text * 2
                                        if len(text) < 4000 else text[:4000]})
    assert r.status_code == 200, r.text
    assert time.perf_counter() - start < 3
