from claimdesk import ai, db

STANDARDS = [{"id": i, "title": t, "body": b} for i, t, b in db.STANDARDS]
QUESTION = "How often do we contact the client?"


def test_invented_citation_is_rejected():
    a = ai.answer(QUESTION, "", STANDARDS, chat=lambda *_: ("Weekly [SOP-99].", "m"))
    assert "SOP-99" in a["checked"] and a["source"].startswith("Quoted")


def test_cited_answer_is_kept():
    a = ai.answer(QUESTION, "", STANDARDS, chat=lambda *_: ("Every 14 days [SOP-5].", "m"))
    assert a["source"] == "m" and [s["id"] for s in a["cited"]] == ["SOP-5"]


def test_claude_request_shape(monkeypatch):
    seen = {}

    def fake(url, body, headers):
        seen.update(url=url, body=body, headers=headers)
        return {"content": [{"type": "text", "text": "Every 14 days [SOP-5]."}]}

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(ai, "post", fake)
    assert ai.answer(QUESTION, "", STANDARDS)["text"].endswith("[SOP-5].")
    assert seen["url"].endswith("/v1/messages") and seen["headers"]["anthropic-version"]
    assert seen["body"]["system"] == ai.SYSTEM
