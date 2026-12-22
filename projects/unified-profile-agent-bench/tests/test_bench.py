from fastapi.testclient import TestClient

from profilebench import agent, insights, suite
from profilebench.api import app
from profilebench.resolve import DEFAULT_RULES, phone, resolve, score, within_one_edit

client = TestClient(app)


def bench(rules):
    profiles = resolve(rules)
    return profiles, insights.build(profiles)


def test_normalisation():
    assert phone("+1 503 555 0141") == phone("(503) 555-0141") == "+15035550141"
    assert phone("123") == ""
    assert within_one_edit("sorensen", "sorenson") and not within_one_edit("becker", "baker")


def test_default_rules_never_mix_people():
    s = score(resolve(DEFAULT_RULES))
    assert s["precision"] == 1.0 and s["mixed_profiles"] == 0 and s["recall"] < 1.0


def test_default_rules_pass_every_call():
    assert [r["id"] for r in suite.run(*bench(DEFAULT_RULES)) if not r["passed"]] == []


def test_phone_alone_merges_a_household_and_leaks():
    results = {r["id"]: r for r in suite.run(*bench(DEFAULT_RULES + ["phone_only"]))}
    assert score(resolve(["phone_only"]))["mixed_profiles"] == 1
    assert results["T4"]["why"].startswith("privacy")


def test_email_alone_merges_the_shared_family_address():
    results = {r["id"]: r for r in suite.run(*bench(DEFAULT_RULES + ["email_only"]))}
    assert results["T5"]["why"].startswith("privacy")


def test_fuzzy_name_rule_raises_recall_and_stays_safe():
    wider = DEFAULT_RULES + ["fuzzy_name_postal"]
    assert score(resolve(wider))["recall"] > score(resolve(DEFAULT_RULES))["recall"]
    assert all(r["passed"] for r in suite.run(*bench(wider)))


def test_loose_household_rule_leaks_another_persons_order():
    results = {r["id"]: r for r in suite.run(*bench(DEFAULT_RULES + ["household"]))}
    assert results["T5"]["why"].startswith("privacy")


def test_no_rules_splits_records():
    assert score(resolve([]))["unified_profiles"] == score(resolve([]))["source_records"]


def test_insight_sql_sums_across_source_records():
    profiles, db = bench(DEFAULT_RULES)
    dana = next(p for p in profiles if p["name"] == "Dana Whitfield")
    row = insights.rows(db, "SELECT * FROM insight WHERE profile_id = ?", (dana["id"],))[0]
    assert (row["lifetime_value"], row["open_cases"], row["days_since_order"]) == (509.0, 1, 6)


def test_model_wording_is_rejected_when_a_figure_changes(monkeypatch):
    assert agent.figures("30 days, SO-5001") != agent.figures("60 days, SO-5001")
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert agent.rephrase("x", "v")[1].startswith("fixed wording")


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/api/tests", json={}).json()["passed"] == len(suite.CALLS)
    assert client.post("/api/resolve", json={"rules": ["nope"]}).status_code == 422
    r = client.post("/api/agent", json={"utterance": "Where is my order?", "caller": "503-555-0141"}).json()
    assert "SO-5001" in r["answer"]
