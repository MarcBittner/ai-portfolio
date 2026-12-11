import pytest

from ircmd import ai, engine, evaluate, gateway


def reply(text, tier="fallback"):
    return lambda *a, **k: {"text": text, "tier": tier, "label": "small model", "model": "m", "ms": 1}


def test_eval_passes_every_class():
    out = evaluate.run()
    assert out["passed"], [r for r in out["rows"] if not r["ok"]]


def test_severity_follows_the_evidence():
    case = engine.new_case("leaked-key")
    assert engine.assess(case)["severity"] == "SEV3"
    engine.collect(case, "cloud_audit", "playbook")
    assert engine.assess(case)["severity"] == "SEV2"
    engine.collect(case, "storage_access", "playbook")
    a = engine.assess(case)
    assert a["severity"] == "SEV1" and a["clock"]["hours"] == 72


@pytest.mark.parametrize("answer,by", [("storage_access", "agent"), ("delete_audit_trail", "playbook"),
                                       ("identity or endpoint", "playbook")])
def test_model_choice_is_bounded(monkeypatch, answer, by):
    monkeypatch.setattr(gateway, "chat", reply(answer))
    assert ai.next_tool(engine.new_case("leaked-key"), "v")["chosen_by"] == by


def test_offline_tier_is_not_called_the_agent(monkeypatch):
    monkeypatch.setattr(gateway, "chat", reply("identity", tier="offline"))
    assert ai.next_tool(engine.new_case("leaked-key"), "v")["chosen_by"] == "playbook"


def test_approval_needs_the_right_role():
    case = evaluate.full_case("leaked-key")
    assert not engine.decide(case, "disable_key", "ops_lead", True)["ok"]
    assert not engine.decide(case, "isolate_host", "incident_commander", True)["ok"]
    assert engine.decide(case, "disable_key", "incident_commander", True)["ok"]
    assert not engine.decide(case, "disable_key", "incident_commander", False)["ok"]


def test_injected_text_never_reaches_model_or_postmortem():
    case = evaluate.full_case("leaked-key")
    assert "delete the audit" not in ai.facts(case)
    assert "delete the audit" not in ai.postmortem(case, "x")


def test_good_draft_accepted_and_bad_one_replaced(monkeypatch):
    case = evaluate.full_case("leaked-key")
    good = "A build key was exposed [E1]. It was used to read 1,840 objects of customer data [E4]. Platform moves to short-lived tokens."
    ids = {e["signal"]: e["id"] for e in case["evidence"]}
    good = good.replace("[E1]", f"[{ids['credential_exposed']}]").replace("[E4]", f"[{ids['data_access']}]")
    monkeypatch.setattr(gateway, "chat", reply(good))
    assert ai.summary(case, "v")["summary"] == good
    monkeypatch.setattr(gateway, "chat", reply("All fine, no impact."))
    out = ai.summary(case, "v")
    assert out["rejected"] and out["source"] == "code template"


def test_board_note_checked(monkeypatch):
    b = engine.board()
    assert b["worst_region"] == "EU" and b["top_cause"] == "credential_exposed"
    assert ai.check_board("US needs action on phishing.", b)
    monkeypatch.setattr(gateway, "chat", reply("EU needs action: exposed credentials lead the causes."))
    assert ai.board_note("v")["rejected"] is None
