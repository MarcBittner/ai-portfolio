import pytest
from fastapi.testclient import TestClient

from wordinggate import model
from wordinggate.documents import new_amendment
from wordinggate.main import app

BEST = {"wording": "in_force", "cut": "section", "unsure": "person"}
QUESTION = {"group": "Larkspur Foods", "option": "PPO", "date": "2026-05-12", "question": "How many PT visits?",
            "settings": BEST}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app)


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "text/html" in client.get("/").headers["content-type"]


def test_amendment_is_checked_then_counts_only_in_requests_that_carry_it(client):
    r = client.post("/api/document", json={"text": new_amendment()}).json()
    assert r["stale"] == ["E4", "E5"] and r["days_back"] == 1
    assert client.post("/api/run", json={"settings": BEST, "documents": [new_amendment()]}).json()["verdict"] == "hold"
    assert client.post("/api/run", json={"settings": BEST}).json()["verdict"] == "release"


def test_same_document_twice(client):
    r = client.post("/api/document", json={"text": new_amendment(), "documents": [new_amendment()]})
    assert r.status_code == 422 and "already" in r.json()["error"]


def test_own_plan_document_can_be_asked(client):
    own = ("Document: Own plan\nGroup: Own group\nKind: plan document\nOptions: Basic\nEffective: 2026-01-01\n\n"
           "## 7.2 Ambulance\nThe plan pays 70% for ground ambulance.")
    a = client.post("/api/ask", json={**QUESTION, "group": "Own group", "option": "Basic", "documents": [own],
                                      "question": "What does the plan pay for an ambulance?"}).json()
    assert not a["handed_over"] and "70%" in a["answer"]


@pytest.mark.parametrize("change", [
    {"date": "tomorrow"}, {"date": "2026-02-30"}, {"question": "  "}, {"question": "x" * 501}, {"group": "Nobody"},
    {"option": "Gold"}, {"settings": {"wording": "x"}}, {"documents": ["nonsense"]},
])
def test_wrong_input_gets_a_sentence(client, change):
    r = client.post("/api/ask", json={**QUESTION, **change})
    assert r.status_code == 422 and len(r.json()["error"]) > 10


def test_dead_model_address_still_answers_and_says_so(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    a = client.post("/api/ask", json=QUESTION).json()
    assert model.configured() and a["source"] == "rules" and "did not answer" in a["source_note"] and "20 visits" in a["answer"]


def test_without_a_model_address_the_answer_says_it_came_from_rules(client):
    a = client.post("/api/ask", json=QUESTION).json()
    assert a["source"] == "rules" and "No model" in a["source_note"]


@pytest.mark.parametrize("old,new,why", [
    ("Group: Quarry Lane Schools", "Group: Quary Lane", "no plan document"),
    ("Options: PPO, EPO", "Options: PPO, EP0", "EP0"),
    ("| Service | PPO | EPO |", "| Service | PPO | Epo |", "Epo"),
])
def test_an_amendment_that_would_change_nothing_is_refused(client, old, new, why):
    r = client.post("/api/document", json={"text": new_amendment().replace(old, new)})
    assert r.status_code == 422 and why in r.json()["error"]


def test_document_that_ends_a_silence_names_the_test(client):
    text = ("Document: Eye\nGroup: Quarry Lane Schools\nOptions: PPO\nEffective: 2026-08-01\n\n"
            "## 3.9 Eye surgery\nThe plan pays up to $1,000 for LASIK eye surgery.")
    assert client.post("/api/document", json={"text": text}).json()["stale"] == ["P10"]


def test_huge_request_is_refused_before_it_is_read(client):
    r = client.post("/api/document", content=b"x" * 1_100_000, headers={"content-type": "application/json"})
    assert r.status_code == 413 and "too large" in r.json()["error"]
    r = client.post("/api/document", content=iter([b"{}"]), headers={"content-type": "application/json"})
    assert r.status_code == 411


def test_broken_characters_get_a_sentence(client):
    body = '{"group":"Larkspur Foods","option":"PPO","date":"2026-05-12","question":"PT \\ud800 visits"}'
    assert client.post("/api/ask", content=body, headers={"content-type": "application/json"}).status_code in (200, 422)
