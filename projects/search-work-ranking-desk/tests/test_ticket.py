"""What a team receives: every page named, one ticket for a batch, and the number the later check needs."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from rankdesk import ticket
from rankdesk.curve import Curve
from rankdesk.export import Row
from rankdesk.main import app
from rankdesk.models import Request, Settings
from rankdesk.outcome import assess, delivery

client = TestClient(app)
NONE = dict.fromkeys(("ai_overview", "chatgpt", "perplexity", "gemini"), "none")


@pytest.fixture
def ws(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return client.get("/api/sample").json()


def write(ws, i):
    r = client.post("/api/ticket", json={"workspace": ws, "id": i})
    assert r.status_code == 200, r.text
    return r.json()


def test_work_on_two_pages_names_both(ws):
    t = write(ws, "R-05")
    assert "/insulin-resistance and learn.quillfern.example/insulin-resistance-diet" in t["do"]


def test_model_text_that_forgets_a_page_is_thrown_away(ws):
    f = {**write(ws, "R-05"), "sells": False}
    assert ticket.problem("It is not cited.", f"Change {f['pages'][0]}.", f) == "did not name every page"
    assert not ticket.problem("It is not cited.", f"Change {f['pages'][0]} and {f['pages'][1]}.", f)


@pytest.mark.parametrize("asked", ["B-1", "R-15"])
def test_a_batch_is_one_ticket_for_all_its_pages(ws, asked):
    t = write(ws, asked)
    assert t["title"] == "Batch of 3 small title changes on Shop" and len(t["pages"]) == 3
    assert all(p in t["do"] for p in t["pages"])
    assert "products/zinc: Zinc picolinate, 60 capsules" in t["wording"]
    # 27.3 + 33.6 + 26.0 clicks were counted one by one; the list shows 87 for the batch.
    assert t["expect"].startswith("87 more")


def test_wording_is_called_approved_only_when_nobody_must_sign_it(ws):
    assert write(ws, "R-05")["signed"] is False
    assert write(ws, "R-17")["signed"] is True


def test_the_check_names_the_calculated_gain_before_the_discount(ws):
    # (2681-294) + (1111-265) + (680-179) lost clicks, of which 80% are expected back.
    t = write(ws, "R-06")
    assert "2,987" in t["expect"] and "3,734" in t["check"]


def test_citation_work_is_checked_by_citations_too(ws):
    check = write(ws, "R-05")["check"]
    assert "AI Overviews cite us on 0 of 7" in check and "ChatGPT on 1 of 7" in check and "Gemini on 0 of 6" in check


def test_other_groundwork_does_not_get_the_reviewer_checks(ws):
    assert "reviewer" in " ".join(write(ws, "R-04")["accept"])
    next(r for r in ws["requests"] if r["id"] == "R-04")["title"] = "Move the guides to the new page template"
    assert "reviewer" not in " ".join(write(ws, "R-04")["accept"])


@pytest.mark.parametrize("text", ["It will rank first.", "You reach position 1 soon.", "This gets the first place.", "Guaranteed."])
def test_a_promised_ranking_is_caught(text):
    f = {"pages": ["x.example/a"], "wording": "", "searches": [], "title": "1"}
    assert ticket.problem(text, "Change x.example/a.", f) == "promised a ranking"


def test_the_model_call_carries_a_model_name_and_a_key_when_given(monkeypatch):
    seen = {}

    class Answer:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, *a): return json.dumps({"choices": [{"message": {"content": "hi"}}]}).encode()

    def fake(req, timeout):
        seen.update(url=req.full_url, body=json.loads(req.data), key=req.get_header("Authorization"))
        return Answer()

    monkeypatch.setattr(ticket.urllib.request, "urlopen", fake)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.example/v1/")
    monkeypatch.setenv("LLM_MODEL", "small")
    monkeypatch.setenv("LLM_API_KEY", "k")
    assert ticket.gateway("s", "p")[0] == "hi"
    assert seen["url"] == "http://model.example/v1/chat/completions"
    assert seen["body"]["model"] == "small" and seen["key"] == "Bearer k"


def test_a_share_without_results_is_called_a_starting_guess(ws):
    facts = client.post("/api/plan", json=ws).json()["facts"]
    assert "starting guess" in facts["R-01"]["steps"][-1]["note"]
    assert "results you counted" in facts["R-03"]["steps"][-1]["note"]


def test_a_large_merge_stays_quick():
    rows = [Row(f"q{i // 2}", f"x.example/{i % 2}", 1, 100, 5, None, NONE) for i in range(20000)]
    start = time.time()
    assess(Request(id="a", title="t", kind="merge", pages=["x.example/0", "x.example/1"]), rows, Settings(), delivery([]), Curve([]))
    assert time.time() - start < 1.5


@pytest.mark.parametrize("change,words", [
    (lambda w: w["requests"][0].update(pages=["x" * 400]), "R-01, pages: longer than 300 characters."),
    (lambda w: w["settings"].update(brand_terms=["x" * 80]), "Branded terms: longer than 60 characters."),
    (lambda w: w["requests"][0].update(pages=["x"] * 51), "R-01, pages: more than 50 entries."),
    (lambda w: w["requests"][0].update(places=9), "R-01, places to move up: must be 5 or less."),
    (lambda w: w["results"][0].update(changed_before=[1] * 61), "S-1, weeks before: more than 60 entries."),
    (lambda w: w["settings"].update(dev="many"), "Development hours: must be a number."),
])
def test_limits_are_explained_in_plain_words(ws, change, words):
    change(ws)
    assert client.post("/api/plan", json=ws).json()["detail"] == words
