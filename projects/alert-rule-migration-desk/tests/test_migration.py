import pytest
from fastapi.testclient import TestClient

from rulemigrate import engine, llm, suggest
from rulemigrate.api import app
from rulemigrate.data import LEGACY_RULES

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def repair(rule):
    fixes = {}
    for _ in range(3):
        res = suggest.suggest(rule, fixes)
        if res["slot"] is None:
            break
        assert res["attempts"][-1]["accepted"], res
        fixes[res["slot"]] = res["attempts"][-1]["pattern"]
    return fixes


def test_literal_conversion_differs_on_every_rule():
    assert not any(engine.compare(r, engine.convert(r))["parity"] for r in LEGACY_RULES)


def test_glob_anchor_loss_adds_unrelated_hosts_and_case_loss_drops_one():
    c = engine.compare(LEGACY_RULES[0], engine.convert(LEGACY_RULES[0]))
    assert c["extra"] == ["A05", "A06"]
    assert c["missed"] == ["A03"]


@pytest.mark.parametrize("rule", LEGACY_RULES, ids=lambda r: r["id"])
def test_every_rule_can_be_repaired_to_parity(rule):
    assert engine.compare(rule, engine.build_policy(rule, repair(rule)))["parity"]


def test_waves_go_only_when_proven_and_in_order():
    start = client.post("/api/migration", json={}).json()
    assert [w["status"] for w in start["waves"]] == ["HOLD", "HOLD"]
    wave2 = {r["id"]: repair(r) for r in LEGACY_RULES if r["wave"] == 2}
    only_two = client.post("/api/migration", json={"fixes": wave2}).json()
    assert [w["status"] for w in only_two["waves"]] == ["HOLD", "WAITING"]
    everything = {r["id"]: repair(r) for r in LEGACY_RULES}
    done = client.post("/api/migration", json={"fixes": everything}).json()
    assert [w["status"] for w in done["waves"]] == ["GO", "GO"]
    assert "5 of 5 rules proven" in done["update"]


def test_over_broad_suggestion_is_rejected():
    res = suggest.suggest(LEGACY_RULES[0], {}, bad=True)
    assert res["attempts"][0]["accepted"] is False
    assert "wrongly added" in res["attempts"][0]["reason"]
    assert res["attempts"][1]["accepted"] is True


def test_model_answer_is_checked_by_replay(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("`/(?i)^db-/`", "free", "test model"))
    res = suggest.suggest(LEGACY_RULES[0], {})
    assert res["attempts"][0]["by"] == "test model"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("db", "free", "test model"))
    res = suggest.suggest(LEGACY_RULES[0], {})
    assert [a["accepted"] for a in res["attempts"]] == [False, True]


@pytest.mark.parametrize("pattern", ["(a+)+$", "(", "x" * 200, ""])
def test_unsafe_or_invalid_patterns_are_refused(pattern):
    r = client.post("/api/migration", json={"fixes": {"R2": {"1": pattern}}})
    assert r.status_code == 400


def test_extraction_must_keep_the_group_name():
    assert engine.check_pattern(engine.convert(LEGACY_RULES[1]), "extract", "job (.+)")


def test_ticket_correlation_id_is_stable():
    policy = engine.convert(LEGACY_RULES[0])
    inc = engine.run_new(policy)[0]
    assert engine.ticket(policy, inc)["correlation_id"] == engine.ticket(policy, inc)["correlation_id"]


def test_page_health_and_unknown_rule():
    assert client.get("/health").json()["ok"]
    assert "Alert rule migration desk" in client.get("/").text
    assert client.post("/api/suggest", json={"rule_id": "R9"}).status_code == 404


def test_a_fix_that_recovers_only_some_missed_alerts_is_rejected():
    res = suggest.evaluate(LEGACY_RULES[4], {}, "0", r"(?i)^certificate .* expires")
    assert res["accepted"] is False
