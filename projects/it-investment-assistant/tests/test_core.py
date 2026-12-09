import pytest

from itadvisor import analytics, assistant, data, evaluate, rules
from itadvisor.graph import ExportError, parse


def test_edges_carry_evidence_and_nothing_is_unresolved(graph):
    assert graph.unresolved == []
    assert "settings line" in graph.edges[("order-api", "orders-db")]
    assert graph.edges[("warehouse-lake", "erp-db")].startswith("state:")


def test_impact_is_transitive(graph):
    assert graph.impact("payment-gw")["web-store"] == ["payment-gw", "order-api", "web-store"]
    assert graph.impact("fax-server") == {}
    assert set(graph.needs("web-store")) >= {"order-api", "orders-db", "auth-svc"}


def test_unknown_hosts_are_reported():
    ex = data.exports()
    ex["settings"] += "[order-api]\nCACHE=redis://nowhere:6379\n"
    assert any("nowhere" in u for u in parse(**ex).unresolved)


@pytest.mark.parametrize("inventory", ["", "id,kind\nx,y", "id,kind,name,description,annual_cost_usd\na,b,c,d,lots"])
def test_bad_inventory_is_refused(inventory):
    with pytest.raises(ExportError):
        parse(inventory, "", "")


def test_objectives_flow_down_and_rules_trace(graph):
    recs = {r["id"]: r for r in rules.recommend(graph)}
    assert "digital-sales" in recs["orders-db"]["objectives"]
    assert {f["rule"] for f in recs["orders-db"]["fired"]} >= {"carries-objective", "out-of-support", "wide-blast-radius"}
    assert recs["crm-legacy"]["action"] == "consolidate"


def test_funding_stays_within_budget(graph):
    plan = rules.fund(rules.recommend(graph), 100_000)
    assert 0 < plan["spent"] <= 100_000 and plan["deferred"]
    assert rules.fund(rules.recommend(graph), 0)["chosen"] == []


def test_column_store_totals_match_inventory(graph):
    recs = rules.recommend(graph)
    by_objective, by_action = analytics.run(recs)
    total = sum(r["annual_cost"] for r in recs)
    assert sum(r[2] for r in by_action["rows"]) == total
    assert abs(sum(r[1] for r in by_objective["rows"]) - total) <= len(by_objective["rows"])


def test_validator_rejects_invented_systems_and_numbers():
    facts = "If orders-db fails, 1 systems are affected: order-api."
    ids = ["orders-db", "order-api"]
    all_ids = [*ids, "crm-db"]
    assert assistant.violations("order-api stops without orders-db.", facts, ids, all_ids) == []
    assert assistant.violations("order-api and crm-db stop.", facts, ids, all_ids)
    assert assistant.violations("order-api loses 40% of orders.", facts, ids, all_ids)
    assert assistant.violations("Everything is fine.", facts, ids, all_ids)


def test_reversed_dependency_is_caught():
    names = ["orders-db", "Orders database"]
    assert assistant.reversed_direction("The orders database depends on the order-api and web-store.", "impact", names)
    assert not assistant.reversed_direction("order-api and web-store depend on orders-db.", "impact", names)
    assert not assistant.reversed_direction("If orders-db fails, web-store, which relies on it, stops.", "impact", names)
    assert assistant.reversed_direction("auth-svc depends on orders-db.", "needs", names)
    assert not assistant.reversed_direction("orders-db depends on nothing.", "needs", names)


def test_model_reply_is_checked_and_labelled(graph, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.setattr(assistant, "_call", lambda *a: ("crm-db breaks too.", "fallback", "small model"))
    out = assistant.ask(graph, "what depends on orders-db")
    assert out["rejected"] and out["answer"] == out["facts"] and out["tier"] == "fallback"
    monkeypatch.setattr(assistant, "_call", lambda *a: ("order-api depends on orders-db.", "free", "free model"))
    full = "order-api, payment-gw, warehouse-lake, bi-reports, mobile-app and web-store depend on orders-db."
    monkeypatch.setattr(assistant, "_call", lambda *a: (full, "free", "free model"))
    assert assistant.ask(graph, "what depends on orders-db")["answer"] == full
    monkeypatch.setattr(assistant, "_call", lambda *a: ("orders-db goes down.", "free", "free model"))
    assert any("leaves out" in r for r in assistant.ask(graph, "what depends on orders-db")["rejected"])


def test_intents_and_eval_gate(graph):
    assert assistant.intent("what does the web store depend on?") == "needs"
    assert assistant.intent("what depends on orders-db") == "impact"
    assert assistant.intent("should we retire the fax server") == "advice"
    report = evaluate.run()
    assert report["gate"], report


def test_model_is_handed_the_whole_dependant_list(graph, monkeypatch):
    bad = "The web-store and mobile-app would break if the payment connector (payment-gw) goes down."
    sent = []
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.setattr(assistant, "_call", lambda user, visitor: sent.append(user) or (bad, "fallback", "small model"))
    out = assistant.ask(graph, "what depends on payment-gw")
    assert out["rejected"] == ["leaves out order-api"] and out["answer"] == out["facts"]
    assert sent[0].endswith("of this form: If payment-gw fails, it affects order-api, mobile-app, web-store.")


def test_indirect_dependants_called_direct_are_rejected(graph, monkeypatch):
    bad = "The payment connector (payment-gw) breaking affects the order-api, mobile-app, and web-store systems directly."
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.setattr(assistant, "_call", lambda *a: (bad, "fallback", "small model"))
    out = assistant.ask(graph, "what depends on payment-gw")
    assert out["rejected"] == ["calls indirect links direct"] and out["answer"] == out["facts"]
