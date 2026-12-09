import io
import urllib.error
import urllib.request

import pytest

from pilot_desk import analyst, discovery, evaluate, llm, semantic, warehouse


def reply(text):
    return lambda *a, **k: llm.Reply(text, "free", "test model")


def test_offline_gate_passes():
    r = evaluate.report()
    assert r["gate_passed"], [c for c in r["cases"] if not c["pass"] and c["class"] != "held_out"]


def test_revenue_excludes_returns():
    got = analyst.ask("Revenue in Q3", use_model=False)
    _, rows = warehouse.run("select round(sum(amount_usd), 2) from orders where status='complete'"
                            " and order_date between '2026-07-01' and '2026-09-30'")
    assert got["rows"][0][0] == rows[0][0]


@pytest.mark.parametrize("text", [
    '{"metric": "profit"}',
    '{"metric": "orders"}',
    '{"metric": "revenue", "group_by": "q3"}',
    "I think revenue is up",
])
def test_bad_model_plan_is_rejected_and_rules_answer(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", reply(text))
    got = analyst.ask("Revenue in the West")
    assert got["plan"]["filters"] == {"region": "West"}
    assert "rejected" in got["source"]


def test_model_cannot_add_or_drop_filters(monkeypatch):
    monkeypatch.setattr(llm, "chat", reply('{"metric": "revenue", "group_by": null, "filters": {"region": "East"}}'))
    assert analyst.ask("Revenue in the West in Q2")["plan"] == {
        "metric": "revenue", "group_by": None, "filters": {"region": "West"}, "period": "q2"}


def test_paraphrase_needs_confirmation(monkeypatch):
    monkeypatch.setattr(llm, "chat", reply('{"metric": "revenue"}'))
    got = analyst.ask("How much did contractors buy from us in Q1?")
    assert got["status"] == "needs_confirmation" and got["rows"]
    assert got["plan"]["filters"] == {"segment": "Contractor"}


def test_unmodelled_never_reaches_model(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: pytest.fail("model called"))
    assert analyst.ask("margin by region")["status"] == "abstained"


@pytest.mark.parametrize("sql", [
    "delete from orders",
    "select contact_email from customers",
    "select * from customers",
    "select 1; drop table orders",
    "attach database ':memory:' as x",
])
def test_untrusted_sql_is_blocked(monkeypatch, sql):
    monkeypatch.setattr(llm, "chat", reply(sql))
    assert analyst.raw_sql("x")["error"]
    assert warehouse.run("select count(*) from orders")[1][0][0] == 3000


def test_invented_quote_is_dropped(monkeypatch):
    monkeypatch.setattr(llm, "chat", reply("2 launch_blocker\n99 scale"))
    got = discovery.extract(discovery.SAMPLE_NOTES)
    assert got["rejected_model_lines"] == 1
    assert all(r["quote"] in discovery.SAMPLE_NOTES for r in got["requirements"])
    assert got["requirements"][0]["found_by"] == "model"
    assert any(r["found_by"] == "rules" for r in got["requirements"])


def test_gate_needs_every_blocking_decision():
    reqs = discovery.extract(discovery.SAMPLE_NOTES, use_model=False)["requirements"]
    items = discovery.open_items(reqs)
    assert not discovery.gate(reqs, items, True)["technical_yes"]
    for i in items:
        i["decision"] = "done"
    assert discovery.gate(reqs, items, True)["technical_yes"]
    assert not discovery.gate(reqs, items, False)["technical_yes"]
    assert {r["fit"] for r in reqs} == {"product", "config", "custom", "gap"}


def test_yaml_lists_every_metric():
    assert all(f"name: {m}" in semantic.to_yaml() for m in semantic.METRICS)


def test_busy_gateway_falls_back(monkeypatch):
    calls = []

    def busy(*a, **k):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error": {"retryable": true}}'))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setenv("LLM_RETRY_WAIT", "0")
    monkeypatch.setattr(urllib.request, "urlopen", busy)
    got = analyst.ask("Revenue by region")
    assert got["status"] == "answered" and "busy" in got["source"] and len(calls) == 3


def test_partner_words_outrank_model_kind(monkeypatch):
    monkeypatch.setattr(llm, "chat", reply("2 compliance\n9 launch_blocker"))
    assert discovery.extract(discovery.SAMPLE_NOTES)["requirements"][0]["kind"] == "launch_blocker"
    nice = next(r for r in discovery.extract(discovery.SAMPLE_NOTES)["requirements"] if "nice" in r["quote"])
    assert nice["kind"] == "nice_to_have"
