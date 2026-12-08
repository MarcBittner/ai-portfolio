from fastapi.testclient import TestClient

from ragconnector import answer, api, audit, data, evals, identity, mapping

client = TestClient(api.app)


def test_acceptance_passes_and_catches_a_removed_filter():
    assert evals.run()["accepted"]
    broken = evals.run(break_filter=True)
    assert not broken["accepted"]
    assert [r for r in broken["table"] if r["check"] == "not entitled sees nothing"][0]["failed"]


def test_every_source_maps_and_quarantines_and_redacts():
    for src in data.SOURCES.values():
        assert mapping.validate(src["records"], mapping.heuristic(src["records"]))["ok"]
    wiki = data.SOURCES["wiki"]["records"]
    out = mapping.validate(wiki, mapping.heuristic(wiki))
    assert [q["id"] for q in out["quarantined"]] == ["W-4"]
    assert "sk-live" not in str(out["docs"]) and out["redactions"]
    cases = data.SOURCES["cases"]["records"]
    assert [q["id"] for q in mapping.validate(cases, mapping.heuristic(cases))["quarantined"]] == ["C-19"]


def test_model_mapping_is_validated(monkeypatch):
    bad = '{"id":"pg","title":"hdg","body":"txt","groups":"seen_by","classification":"lvl"}'
    monkeypatch.setattr(mapping.gateway, "chat", lambda *a, **k: {"text": bad, "tier": "fallback", "label": "small", "model": "m", "ms": 1})
    out = mapping.propose("wiki")
    assert out["by"] == "name-matching rules" and "rejected" in out["note"] and out["mapping"]["groups"] == "aud"


def test_model_answers_are_checked(monkeypatch):
    def reply(text):
        monkeypatch.setattr(answer.gateway, "chat", lambda *a, **k: {"text": text, "tier": "fallback", "label": "small", "model": "m", "ms": 1})
        return answer.ask(identity.mint("ben"), "What is the price target for Harbor Rail?")

    assert reply("The target is 48 dollars [F-3].")["by"].startswith("language model")
    assert "number" in reply("The target is 90 dollars [F-3].")["note"]
    assert "not retrieved" in reply("It is 48 dollars [F-4].")["note"]
    assert "no citation" in reply("48 dollars.")["note"]


def test_hidden_and_missing_look_the_same():
    hidden = answer.ask(identity.mint("dev"), "What is the research analyst compensation band?", use_model=False)
    missing = answer.ask(identity.mint("dev"), "What is the parking garage gate code?", use_model=False)
    assert hidden["answer"] == missing["answer"] == answer.NO_ANSWER


def test_audit_detects_edits_and_holds_no_text():
    answer.ask(identity.mint("ana"), "Why is there an alert on the Harbor Rail trade?", use_model=False)
    log = audit.entries()
    assert audit.verify(log)["ok"] and "Harbor" not in str(log)
    log[-1]["user"] = "x"
    assert not audit.verify(log)["ok"]


def test_api():
    assert client.get("/health").json()["ok"]
    assert "chart/values.yaml" in client.get("/api/setup").json()["files"]
    assert client.get("/api/file", params={"name": "../api.py"}).status_code == 404
    forged = client.post("/api/ask", json={"user": "dev", "question": "compensation band?", "token_attack": "forged", "use_model": False}).json()
    assert forged["verdict"] == "token refused"
