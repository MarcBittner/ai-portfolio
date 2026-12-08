import json

from ikeval import llm
from ikeval.assist import answer_with_model, propose
from ikeval.build import build
from ikeval.data import CUSTOMERS


def _fake(text, tier="fallback"):
    return lambda *a, **k: llm.Reply(text, tier, "small model")


def _item(c, iid):
    return next(i for i in build(c)["items"] if i["id"] == iid)


def test_model_answer_kept_only_with_verbatim_quote(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    c = CUSTOMERS["labs"]
    it = _item(c, "labs-08")
    good = json.dumps({"answer": "24 hours", "quote": "Haemolysed samples must be recollected within 24 hours."})
    monkeypatch.setattr(llm, "chat", _fake(good))
    r = answer_with_model(c, it)
    assert r["accepted"] and r["pass"] and r["section"] == "SB.2" and r["source"] == "small model"
    bad = json.dumps({"answer": "48 hours", "quote": "Haemolysed samples must be recollected within 48 hours."})
    monkeypatch.setattr(llm, "chat", _fake(bad))
    r = answer_with_model(c, it)
    assert r["accepted"] is False and "rejected" in r["source"] and r["answer"] != "48 hours"


def test_model_garbage_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    c = CUSTOMERS["harbor"]
    monkeypatch.setattr(llm, "chat", _fake("I think it is about three days."))
    r = answer_with_model(c, _item(c, "harbor-02"))
    assert r["accepted"] is False and r["pass"] is True


def test_declining_the_unanswerable_is_accepted(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    c = CUSTOMERS["county"]
    monkeypatch.setattr(llm, "chat", _fake('{"answer": null}'))
    r = answer_with_model(c, _item(c, "county-14"))
    assert r["accepted"] and r["pass"] and r["answer"] is None


def test_proposed_item_validated(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    c = CUSTOMERS["labs"]
    ok = {"question": "How soon must a rejected sample be refrigerated?", "answer": "4 hours",
          "quote": "Samples that cannot be tested within 4 hours must be refrigerated."}
    monkeypatch.setattr(llm, "chat", _fake(json.dumps(ok)))
    p = propose(c, "SB.3", build(c)["items"])
    assert p["accepted"]["origin"] == "model" and not p["reasons"]
    monkeypatch.setattr(llm, "chat", _fake(json.dumps({**ok, "answer": "6 hours"})))
    p = propose(c, "SB.3", build(c)["items"])
    assert p["accepted"] is None and "answer does not appear in the quote" in p["reasons"]
    monkeypatch.setattr(llm, "chat", _fake(json.dumps({**ok, "quote": "Invented sentence about 4 hours."})))
    assert "quote is not verbatim in the cited section" in propose(c, "SB.3", [])["reasons"]


def test_gateway_offline_tier_is_discarded(monkeypatch):
    import io

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps({"choices": [{"message": {"content": "[offline] echo"}}], "x_tier": "offline", "x_label": "offline text"})
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))
    assert llm.chat("s", "p") is None
