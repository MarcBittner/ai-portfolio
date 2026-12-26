import pytest
from fastapi.testclient import TestClient

from licensedesk import main

client = TestClient(main.app)
BLOCKS = [{"id": "a", "collection": "Lattice Letters", "years": "2000-2020"}]


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health():
    assert client.get("/health").status_code == 200


def test_reads_a_letter():
    r = client.post("/api/read-offer", json={"text": "We offer $90,000 to train on Lattice Letters.", "blocks": BLOCKS})
    assert r.status_code == 200
    assert r.json()["fields"]["fee"]["value"] == 90_000


@pytest.mark.parametrize("body", [
    {"text": "", "blocks": BLOCKS}, {"text": "   \n ", "blocks": BLOCKS}, {"text": "x" * 20_001, "blocks": BLOCKS},
    {"text": "We offer $5", "blocks": []}, {"blocks": BLOCKS}, {"text": 4, "blocks": BLOCKS},
])
def test_bad_input_is_refused_in_words(body):
    r = client.post("/api/read-offer", json=body)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_too_many_model_calls_fall_back_to_the_rules(monkeypatch):
    calls = []
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(main.reader, "ask_gateway", lambda t, b: calls.append(1) or ({"fields": {}}, "stub"))
    monkeypatch.setattr(main, "recent_calls", main.deque())
    for _ in range(main.CALLS_PER_MINUTE + 1):
        r = client.post("/api/read-offer", json={"text": "We offer $90,000.", "blocks": BLOCKS})
    assert len(calls) == main.CALLS_PER_MINUTE
    assert r.json()["source"] == "rules" and "busy" in r.json()["note"]


def test_unknown_api_path_is_not_the_page():
    assert client.get("/api/nothing").status_code == 404


def test_a_mistyped_address_leads_back_to_the_desk():
    r = client.get("/offers", headers={"accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/"
    assert client.get("/gone.js").status_code == 404
