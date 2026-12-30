from fastapi.testclient import TestClient

from leasecheck import data, evals, gateway
from leasecheck.api import app

c = TestClient(app)


def review(edits=None):
    r = c.post("/api/review", json={"edits": edits or {}}).json()
    return {f["id"]: f for f in r["findings"]}, r["counts"]


def test_review_verdicts():
    f, counts = review()
    assert {k: v["verdict"] for k, v in f.items()} == {
        "dev-end": "supported", "build-by": "supported", "rent-5": "supported", "setback": "supported",
        "capacity": "supported", "notice": "supported", "bond": "review", "curtail": "rejected"}
    assert counts == {"supported": 6, "review": 1, "rejected": 1}
    assert any("ask again" in s for s in f["dev-end"]["steps"])


def test_verdict_follows_an_edited_document():
    lines = [t for _, t, _ in data.DOCS["drawing"]["lines"]]
    lines[1] = lines[1].replace("120 feet", "160 feet")
    f, _ = review({"drawing": lines})
    assert f["setback"]["claim"] == "The layout meets the residential setback."
    assert review()[0]["setback"]["claim"] == "The layout does not meet the residential setback."


def test_own_finding_with_wrong_number_is_rejected():
    body = {"doc": "permit", "quote": "shall not exceed 80 MWac", "value": "90"}
    assert c.post("/api/check", json=body).json()["verdict"] == "rejected"
    assert c.post("/api/check", json={**body, "value": "80"}).json()["verdict"] == "supported"


def test_wrong_edit_is_refused():
    assert c.post("/api/review", json={"edits": {"lease": ["one line"]}}).status_code == 422


def test_evaluation_reports_the_misses_by_kind():
    r = c.get("/api/evals").json()
    by = {x["fault"]: (x["right"], x["cases"]) for x in r["classes"]}
    assert by["invented quote"] == (3, 3) and by["wrong arithmetic"] == (2, 2)
    assert by["meaning reversed"] == (0, 3)
    assert len(r["misses"]) == 3 and len(evals.CASES) == 19


def test_live_answer_without_a_gateway_says_so():
    r = c.post("/api/ask", json={"question": "How many days notice?"})
    assert r.status_code == 503 and "No live answer" in r.json()["detail"]


def test_live_answer_that_does_not_state_its_number_is_asked_again(monkeypatch):
    quote = '"value": "60", "doc": "lease", "quote": "on sixty (60) days written notice"}'
    replies = iter(['{"claim": "This lease is dated 2025.", ' + quote, '{"claim": "60 days notice.", ' + quote])
    monkeypatch.setattr(gateway, "chat", lambda *a: {"text": next(replies), "model": "m", "tier": "t", "ms": 1})
    r = c.post("/api/ask", json={"question": "How many days notice ends the lease?"}).json()
    assert (r["verdict"], r["attempts"], r["claim"]) == ("supported", 2, "60 days notice.")
