import json

from gw import make_gateway
from policyflow import ask, enrich, search, store
from policyflow.parsers import PARSERS, content_hash
from policyflow.sources import SOURCES


def test_each_layout_parses_to_same_shape():
    for s in SOURCES.values():
        recs = PARSERS[s["format"]](s["body"])
        assert len(recs) == 3
        for r in recs:
            assert r["title"] and r["body"] and r["published"] and r["issuer"] and r["number"]


def test_duplicate_across_sources_is_collapsed():
    a = store.ingest("gazette-html")
    store.ingest("ministry-board-text")
    c = store.ingest("regulator-rss")
    assert len(a["new_ids"]) == 3
    assert len(c["duplicates"]) == 1 and len(c["new_ids"]) == 2
    from policyflow.models import Document
    assert Document.objects.count() == 8
    d = Document.objects.get(pk=a["new_ids"][0])
    assert d.seen_in == "gazette-html,regulator-rss"


def test_hash_ignores_whitespace_and_width():
    assert content_hash("A b", "x　y") == content_hash("Ab", "x y")


def test_rule_enrichment_without_model():
    doc = PARSERS["html"](SOURCES["gazette-html"]["body"])[0]
    e = enrich.enrich(doc)
    assert e["topic"] == "tech-industry" and e["summary_by"] == "rules"
    assert "500亿元" in e["facts"]["amounts"]
    assert e["facts"]["issuer_en"].startswith("General Office")
    assert "No model answered" in e["note"]


def test_model_summary_with_invented_number_is_rejected(monkeypatch):
    srv = make_gateway("SUMMARY: The state funds 900 chip tool projects.\n"
                       "TOPIC: tech-industry")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    doc = PARSERS["html"](SOURCES["gazette-html"]["body"])[0]
    e = enrich.enrich(doc)
    assert e["summary_by"] == "rules" and e["topic_by"] == "model"
    assert not [c for c in e["checks"] if "number" in c["name"]][0]["ok"]


def test_model_summary_with_wrong_scale_is_rejected(monkeypatch):
    srv = make_gateway("TOPIC: tech-industry\nSUMMARY: A $500 billion fund backs chip tools.")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    doc = PARSERS["html"](SOURCES["gazette-html"]["body"])[0]
    e = enrich.enrich(doc)
    assert e["summary_by"] == "rules"
    assert enrich.unit_mismatches("A 50 billion yuan fund", doc["body"]) == []


def test_unformatted_reply_is_used_as_summary_but_still_checked():
    reply = "English output (TOPIC then SUMMARY):\n\nA fund backs chip tools."
    assert enrich.parse_reply(reply) == ("A fund backs chip tools.", "")
    assert enrich.parse_reply("TOPIC: energy\nSUMMARY: x y z") == ("x y z", "energy")


def test_model_topic_disagreeing_with_rule_loses(monkeypatch):
    srv = make_gateway("SUMMARY: A fund supports chip tool research.\nTOPIC: energy")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    doc = PARSERS["html"](SOURCES["gazette-html"]["body"])[0]
    e = enrich.enrich(doc)
    assert e["summary_by"] == "model" and e["topic"] == "tech-industry"
    assert e["topic_by"] == "rules"


def test_good_model_answer_is_kept(monkeypatch):
    srv = make_gateway("SUMMARY: A fund of 50 billion yuan backs chip tools.\n"
                       "TOPIC: tech-industry")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    doc = PARSERS["html"](SOURCES["gazette-html"]["body"])[0]
    e = enrich.enrich(doc)
    assert e["summary_by"] == "model" and e["topic_by"] == "model"
    assert e["model"]["tier"] == "fallback"


def _loaded(client):
    for s in SOURCES:
        client.post("/api/ingest", json.dumps({"source": s}), content_type="application/json")
    for d in client.get("/api/docs").json()["docs"]:
        client.post(f"/api/enrich/{d['id']}", "{}", content_type="application/json")


def test_search_both_languages_and_glossary(client):
    _loaded(client)
    zh = search.search("稀土")
    assert zh["hits"] and "稀土" in zh["hits"][0]["title"]
    en = search.search("rare earth")
    assert en["hits"][0]["id"] == zh["hits"][0]["id"]
    assert en["expansions"] == ["rare earth → 稀土"]
    assert search.search("semiconductor")["hits"][0]["topic"] == "tech-industry"
    assert search.search("xyzzy")["hits"] == []
    exp = search.search("出口", topic="trade-export")["hits"]
    assert exp and all(h["topic"] == "trade-export" for h in exp)


def test_ask_checks_citations(client, monkeypatch):
    _loaded(client)
    srv = make_gateway("Electric cars need a licence from 2027 [1].")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    ok = ask.ask("electric vehicle export")
    assert ok["answer_by"] == "model" and ok["sources"]
    srv2 = make_gateway("Yes, definitely [7].")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv2.server_port}")
    bad = ask.ask("electric vehicle export")
    assert bad["answer_by"] == "extractive" and "rejected" in bad["note"]


def test_api_surface(client):
    assert client.get("/health").json()["ok"] is True
    assert "Policy corpus" in client.get("/").content.decode()
    assert client.post("/api/ingest", "{}", content_type="application/json").status_code == 400
    assert client.post("/api/enrich/999", "{}", content_type="application/json").status_code == 404
    assert client.get("/api/infra").content.decode().startswith("# Reference AWS layout")
    assert client.post("/api/ask", "{}", content_type="application/json").status_code == 400
