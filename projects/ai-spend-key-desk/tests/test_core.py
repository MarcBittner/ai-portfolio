from spendward import agent, brief, data, evaluate, llm, spend
from spendward.desk import Desk


def test_eval_gate():
    report = evaluate.run()
    assert report["passed"], report["failures"]


def test_spike_found_and_quiet_without_it():
    d = Desk()
    flat = [r for r in d.usage if r["day"] <= "2026-06-27"]
    assert any(f["kind"] == "spend_spike" for f in spend.findings(d.keys, d.usage, d.offboarded))
    assert not any(f["kind"] == "spend_spike" for f in spend.findings(d.keys, flat, d.offboarded))


def test_savings_do_not_stack_per_key():
    found = [{"kind": "batch_eligible", "subject": "k", "monthly_usd": 100},
             {"kind": "no_prompt_caching", "subject": "k", "monthly_usd": 60}]
    assert spend.savings_total(found) == 100


def test_commit_never_picks_above_demand():
    case = spend.commit_case([1000.0] * 30)
    assert case["recommended"] == 0
    big = spend.commit_case([6000.0] * 30)
    assert 0 < big["recommended"] <= big["steady_monthly"]
    assert 0 < spend.commit_case(Desk().overview()["daily"])["recommended"] < 52_000


def test_model_cannot_override_stated_values(monkeypatch):
    reply = {"tier": "free", "label": "", "text": '{"monthly_usd": 5, "model": "frontier-large", "days": 7}'}
    monkeypatch.setattr(agent, "chat", lambda *a, **k: reply)
    read = agent.read_request("small key for evals, $900")
    assert read["fields"]["monthly_usd"] == 900 and read["fields"]["model"] == "small-fast"
    assert read["fields"]["days"] == 7
    assert agent.decide("ana", read["fields"])["decision"] == "needs_approval"


def test_invented_figure_is_rejected(monkeypatch):
    monkeypatch.setattr(brief, "chat", lambda *a, **k: {"tier": "free", "label": "", "text": "We commit $999,999."})
    out = brief.negotiation({"steady_monthly": 60000, "recommended": 50000, "discount": 0.08})
    assert out["tier"] == "offline" and "999999" in out["label"].replace(",", "")


def test_gateway_enforces_scope_limit_and_revocation():
    d = Desk()
    assert d.call("gk-expert-ui", "frontier-large", 1)["status"] == 403
    assert d.call("gk-expert-ui", "mid-tier", 10**5)["status"] == 429
    d.offboard_run("ravi", "sam")
    assert d.call("gk-expert-ui", "mid-tier", 1)["status"] == 401


def test_offboarding_includes_direct_provider_key():
    plan = Desk().offboard_plan("dev")
    assert any("pk-direct-77" in s["call"] for s in plan["steps"])
    assert plan["steps"][0]["system"] == "Okta"
    assert set(data.OFFBOARDED) == {"dev"}


def test_gateway_offline_echo_is_not_shown(monkeypatch):
    echo = {"x_tier": "offline", "choices": [{"message": {"content": "[offline] Your input was: x"}}]}
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(llm, "_send", lambda req: echo)
    assert llm.chat("s", "p", "template")["text"] == "template"


def test_new_key_is_not_reported_unused():
    d = Desk()
    key = d.request("ana", "small key for evals, $50")["key"]
    assert key and not any(f["subject"] == key for f in d.overview()["findings"])
