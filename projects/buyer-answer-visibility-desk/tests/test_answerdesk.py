from fastapi.testclient import TestClient

from answerdesk import core, data
from answerdesk.api import app

client = TestClient(app)


def ask(*edits):
    return client.post("/api/audit", json={"edits": list(edits)}).json()


def test_a_better_answer_moves_the_score_by_its_points():
    before = ask()
    after = ask({"q": "best", "engine": "Gemini", "text": "Tallyfern, then Binlane.",
                 "sources": ["https://www.tallyfern.example/a"]})
    assert after["total"]["named"] == before["total"]["named"] + 1
    assert after["total"]["own_cited"] == before["total"]["own_cited"] + 1
    cell = next(c for c in after["cells"] if c["q"] == "best" and c["engine"] == "Gemini")
    assert cell["points"] == 100 and after["baseline"] == before["total"]


def test_a_wrong_fact_is_caught_and_a_rivals_price_is_not_ours():
    assert core.wrong_facts("Tallyfern starts at $65 per user.")
    assert core.wrong_facts("Tallyfern has no SOC 2 report.")
    assert not core.wrong_facts("Tallyfern starts at $40, Binlane at $45.")
    assert not core.wrong_facts("Binlane has no offline mode.")
    assert ask()["actions"][0]["kind"] == "Correct a wrong fact"


def test_the_weak_page_fails_and_the_fixed_page_passes():
    def checks(html):
        return client.post("/api/page", json={"html": html}).json()["checks"]

    assert sum(c["ok"] for c in checks(data.WEAK_PAGE)) == 0
    assert all(c["ok"] for c in checks(data.FIXED_PAGE)), checks(data.FIXED_PAGE)


def test_an_unknown_assistant_is_refused():
    r = client.post("/api/audit", json={"edits": [{"q": "best", "engine": "Nobody", "text": "x"}]})
    assert r.status_code == 422
