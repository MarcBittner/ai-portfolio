from fastapi.testclient import TestClient

from sightdesk import core, llm
from sightdesk.api import app

c = TestClient(app)


def test_defanged_indicators_are_read():
    assert core.indicators("see hxxps://bad[.]example/x and 203.0.113.44.") == [("domain", "bad.example"), ("ip", "203.0.113.44")]


def test_block_list_only_after_approval_and_reopens_on_change():
    b = c.post("/api/board", json={}).json()
    assert b["block_list"] == []
    files = next(x for x in b["clusters"] if x["key"] == "S-106")
    assert files["confidence"] == "medium"
    ok = {"S-106": {"verdict": "approved", "fingerprint": files["fingerprint"]}}
    assert c.post("/api/board", json={"decisions": ok}).json()["block_list"] == ["sync.cdn-files.example"]
    added = [{"reporter": "Transit agency", "text": "blocked sync.cdn-files[.]example"}]
    after = c.post("/api/board", json={"added": added, "decisions": ok}).json()
    changed = next(x for x in after["clusters"] if x["key"] == "S-106")
    assert (changed["status"], changed["confidence"], after["block_list"]) == ("changed", "high", [])


def test_one_reporter_is_not_blocked():
    b = core.board([{"reporter": "food bank", "text": "192.0.2.200 again"}], {})
    g = next(x for x in b["clusters"] if x["key"] == "S-108")
    assert g["reporters"] == 1 and g["block"] == []


def test_built_summaries_pass_their_own_check():
    b = core.board([], {})
    for g in b["clusters"]:
        assert all(s["ok"] for s in core.check(" ".join(g["summary"]), g, b["observations"])), g["key"]


def test_unsupported_sentences_are_refused():
    text = "Everyone was hit [S-999]. The host is 8.8.8.8 [S-101]. An attacker is inside. There were 40 victims [S-101]. The page posts to 203.0.113.44. [S-101]"
    got = c.post("/api/check", json={"key": "S-101", "text": text}).json()["sentences"]
    assert [s["ok"] for s in got] == [False, False, False, False, True], got


def test_model_down_falls_back_to_rule_summary(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "off")
    r = c.post("/api/draft", json={"key": "S-101"}).json()
    assert r["note"] and r["model"] == "" and all(s["ok"] for s in r["sentences"])


def test_model_text_is_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a: ("The host 8.8.8.8 is bad [S-101].", "test model"))
    r = c.post("/api/draft", json={"key": "S-101"}).json()
    assert r["model"] == "test model" and not r["sentences"][0]["ok"]


def test_blank_input_names_the_field():
    r = c.post("/api/board", json={"added": [{"reporter": " ", "text": "x"}]})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "reporter"


def test_page_and_scripts_are_served():
    for path in ("/", "/health", "/static/app.js", "/static/react.production.min.js"):
        assert c.get(path).status_code == 200


def test_leading_citations_stay_with_their_own_sentence():
    b = core.board([], {})
    g = next(x for x in b["clusters"] if x["key"] == "S-106")
    got = core.check("[S-106] A file was dropped. [S-107] A kiosk looked up sync.cdn-files[.]example. It was odd.", g, b["observations"])
    assert [(core.ID.findall(s["text"]), s["ok"]) for s in got] == [(["S-106"], True), (["S-107"], True), ([], False)]
