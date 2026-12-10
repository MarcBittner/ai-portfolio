import pytest
from fastapi.testclient import TestClient

from regpay import llm, sim, triage
from regpay.api import app


@pytest.mark.parametrize("seed", range(200))
@pytest.mark.parametrize("limit", [0, 7500, 50000])
def test_safe_policy_charges_every_card_sale_exactly_once(seed, limit):
    result = sim.run(sim.Policy(offline_limit_cents=limit), seed)
    assert result["double_charged"] == 0
    assert result["left_unpaid"] == 0
    for row in result["rows"]:
        assert row["charges"] == (0 if row["state"] == "other_tender" else 1)


@pytest.mark.parametrize(
    "policy", [sim.Policy(same_key_on_retry=False), sim.Policy(check_before_switch=False)]
)
def test_dropping_either_safeguard_double_charges(policy):
    result = sim.run(policy)
    assert result["double_charged"] > 0
    assert result["overcharged_cents"] > 0


def test_timeout_then_refusal_is_still_unknown():
    procs = {p: sim.Processor(p) for p in (sim.PRIMARY, sim.BACKUP)}
    sale = sim.Sale("S-1", 9.0, 1, 4000)
    sim.ring_up(sale, ["lost_reply", "refused"], sim.Policy(), procs)
    assert sale.state == "held"
    assert not procs[sim.BACKUP].captured


@pytest.mark.parametrize(
    "message,expected",
    list(zip(triage.SAMPLES, ["may_have_charged"] * 2 + ["not_charged", "may_have_charged",
                                                          "declined"], strict=True)),
)
def test_rules_on_samples(message, expected):
    assert triage.rules(message) == expected


def fake(text):
    return lambda *a, **k: llm.Reply(text, "free", "m", "")


def test_model_cannot_make_the_register_less_careful(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake('{"outcome":"not_charged","reason":"x"}'))
    got = triage.triage(triage.SAMPLES[0])
    assert got["final"] == "may_have_charged"
    assert got["gate"].startswith("overruled")


def test_model_can_make_it_more_careful(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake('{"outcome":"may_have_charged","reason":"x"}'))
    assert triage.triage("connect ECONNREFUSED")["final"] == "may_have_charged"


def test_bad_reply_and_no_gateway_fall_back_to_rules(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake("I think it is fine"))
    assert triage.triage(triage.SAMPLES[0])["source"] == "rules only"
    monkeypatch.undo()
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "unavailable" in triage.triage(triage.SAMPLES[0])["gate"]


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert "payment outage" in c.get("/").text
    assert c.post("/api/run", json={}).json()["double_charged"] == 0
    assert c.post("/api/triage", json={"message": "card declined"}).json()["final"] == "declined"
