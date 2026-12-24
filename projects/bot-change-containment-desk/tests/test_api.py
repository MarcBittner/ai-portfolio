import pytest
from fastapi.testclient import TestClient

from botdesk.main import app

client = TestClient(app)
KEYS = ("published", "draft", "cases", "settings")


@pytest.fixture
def sample(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = client.get("/api/sample").json()
    return {k: d[k] for k in KEYS}


def undo(b, key):
    body = {"published": b["published"], "draft": b["draft"], "key": key}
    b["draft"] = client.post("/api/revert", json=body).raise_for_status().json()


def publish(b):
    return client.post("/api/publish", json={**b, "version": "v15"})


def test_the_sample_story_from_blocked_to_published(sample):
    r = client.post("/api/evaluate", json=sample).json()
    assert r["verdict"] == "blocked"
    seen = [[r[k][m] for m in ("total", "contained", "resolved", "false_containment", "cost")] for k in ("published", "draft")]
    # Costs added up by hand: price of each ending times the topic's monthly volume over its number of cases.
    assert seen == [[38, 19, 17, 2, 332098], [38, 22, 18, 4, 307125]]
    assert r["changes"][0]["advice"] == "Deshaz: empeora 3 (1 crítica) y mejora 2."
    assert [c["id"] for c in r["checks"] if c["state"] == "block"] == [
        "critical", "false_containment", "regressions", "promises"]
    assert publish(sample).status_code == 409
    undo(sample, "threshold")
    assert "promesas" in publish(sample).json()["detail"]
    undo(sample, "intent:cancelar_guia:reply")
    done = publish(sample)
    assert done.status_code == 200 and "## Pendiente" in done.json()["release_note"]
    sample["published"] = done.json()["design"]
    assert publish(sample).status_code == 409


def test_glossary_fixes_the_critical_weight_case(sample):
    undo(sample, "threshold")
    body = {"design": sample["draft"], "intent": "cobro_sobrepeso", "cases": sample["cases"]}
    r = client.post("/api/suggest", json=body).json()
    assert r["source"] == "rules" and "c20" in r["phrases"][0]["fixes"]


def test_wrong_input_is_explained_not_crashed(sample):
    bad = {**sample, "draft": {**sample["draft"], "threshold": 7}}
    r = client.post("/api/evaluate", json=bad)
    assert r.status_code == 422 and "0.95" in r.json()["detail"]
    assert client.post("/api/evaluate", content=b"{").status_code == 422
    assert client.post("/api/evaluate", content=b"x" * 700_000).status_code == 413
    body = {"published": sample["published"], "draft": sample["draft"], "key": "intent:nada:reply"}
    assert client.post("/api/revert", json=body).status_code == 409
    twice = {**sample, "cases": [sample["cases"][0]] * 2}
    assert client.post("/api/evaluate", json=twice).status_code == 422
    body = {"design": sample["draft"], "intent": "nada", "cases": []}
    assert client.post("/api/suggest", json=body).status_code == 422
    assert client.post("/api/chat", json={"design": sample["draft"], "messages": ["🙂🙂"]}).json()[0]["kind"] == "fallback"


def test_two_visitors_do_not_share_anything(sample):
    mine = {**sample, "cases": sample["cases"][:2]}
    client.post("/api/evaluate", json=mine)
    assert client.post("/api/evaluate", json=sample).json()["draft"]["total"] == len(sample["cases"])
    assert len(client.get("/api/sample").json()["cases"]) == len(sample["cases"])


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
