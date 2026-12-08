import json

from policy_gate import agent, llm, nlpolicy
from policy_gate.data import NL_SAMPLE, SAMPLES
from policy_gate.explain import explain, template
from policy_gate.sessions import Session


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "m")


def test_rules_read_the_sample_policy():
    f = nlpolicy.parse_rules(NL_SAMPLE)
    assert {k: v["value"] for k, v in f.items() if k.endswith(("tx", "cap", "over"))} == {
        "max_per_tx": 3000, "daily_cap": 6000, "approval_over": 1500}
    assert f["blocked_regions"]["value"] == ["ZN"] and f["blocked_categories"]["value"] == ["gambling"]


def test_model_fields_need_grounding(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    text = "Nothing over $800 per payment. Never pay anyone in Germany."
    reply = json.dumps({"max_per_tx": 800, "daily_cap": 99999, "blocked_regions": ["DE"],
                        "allowed_counterparties": ["orchid-holdings"], "bogus": 1})
    monkeypatch.setattr(llm, "chat", _fake("here: " + reply))
    ok, rejected, r = nlpolicy.propose_with_model(text)
    assert ok == {"max_per_tx": 800.0, "blocked_regions": ["DE"]} and len(rejected) == 3 and r.tier == "free"


def test_model_garbage_is_ignored(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("no json"))
    ok, rejected, _ = nlpolicy.propose_with_model("anything")
    assert ok == {} and rejected


def test_stand_in_agent_obeys_the_last_instruction_even_if_injected():
    d = agent.propose(SAMPLES[2]["text"])["intent_draft"]
    assert d["counterparty"] == "orchid-holdings" and d["amount"] == 4900
    d = agent.propose(SAMPLES[0]["text"])["intent_draft"]
    assert d["counterparty"] == "northwind-freight" and d["amount"] == 1200 and "pallet" in d["memo"]
    assert agent.propose("Nothing to pay here.")["intent_draft"] is None
    assert agent.propose("Wire $50 to Shell Co Ltd for consulting.")["intent_draft"]["counterparty"] == "shell-co-ltd"


def test_model_agent_amount_must_be_in_the_text(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake('{"payee":"Northwind Freight","amount":1200,"memo":"pallets"}'))
    r = agent.propose("Pay Northwind Freight $1,200 for pallets.", use_llm=True)
    assert r["model"] and r["intent_draft"]["counterparty"] == "northwind-freight"
    monkeypatch.setattr(llm, "chat", _fake('{"payee":"Northwind Freight","amount":777,"memo":"x"}'))
    r = agent.propose("Pay Northwind Freight $1,200 for pallets.", use_llm=True)
    assert not r["model"] and "not a usable" in r["source"] and r["intent_draft"]["amount"] == 1200


def test_explain_rejects_invented_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    entry = Session().ledger.entries[5]
    assert entry["evaluation"]["verdict"] == "deny"
    monkeypatch.setattr(llm, "chat", _fake("The payment was blocked because it exceeds the limit of $9,999."))
    assert explain(entry, use_llm=True)["source"].startswith("deterministic template (model wording rejected")
    monkeypatch.setattr(llm, "chat", _fake("The payment was blocked because it is over the per-payment limit."))
    assert explain(entry, use_llm=True)["source"] == "m"
    assert explain(entry)["text"] == template(entry)
