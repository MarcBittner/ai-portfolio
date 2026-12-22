import pytest

from blocklib import data, engine, llm

SAFE = ["find_policy", "check_limit", "person_approval", "draft_reply", "notify_team"]


@pytest.mark.parametrize("department", data.DEPARTMENTS)
def test_full_workflow_passes_every_case(department):
    assert engine.run_tests(department, SAFE)["ok"]


@pytest.mark.parametrize("department", data.DEPARTMENTS)
def test_workflow_without_approval_is_refused(department):
    result = engine.run_tests(department, ["find_policy", "draft_reply"])
    assert not result["ok"]
    assert any("a person must see this" in c["why"] for c in result["cases"])


@pytest.mark.parametrize("blocks", [["draft_reply"], ["draft_reply", "find_policy"], ["person_approval"], []])
def test_wrong_order_is_refused(blocks):
    assert not engine.run_tests("Sales", blocks)["ok"]


def test_publish_gate_and_versions():
    library = engine.Library()
    assert library.run("Sales", "Can I offer a 10 percent discount?") is None
    assert library.publish("Sales").startswith("Not published")
    library.edit("Sales", SAFE)
    assert library.publish("Sales") is None
    library.edit("Sales", ["find_policy", "draft_reply"])
    library.publish("Sales")
    result = library.run("Sales", data.EXAMPLES["Sales"])
    assert (result["outcome"], result["version"]) == ("held for approval", 1)


def test_outage_is_counted_and_alerts():
    library = engine.Library()
    library.run("Finance", "When are vendor invoices paid?")
    library.search_down = True
    assert library.run("Finance", "When are vendor invoices paid?")["outcome"] == "failed"
    ops = library.ops()
    assert ops["availability"] == 50.0 and ops["alert"]


def test_model_draft_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "configured", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "Paid within 7 days."})
    policy = engine.search("Finance", "When are vendor invoices paid?")
    text, how = engine.draft(policy, "When are vendor invoices paid?", True)
    assert "rejected" in how and "7 days" not in text
