from idrollout import evaluate
from idrollout.data import Customer


def test_eval_passes_its_floors():
    res = evaluate.run()
    assert res["passed"], res["metrics"]
    assert all(c["match"] for c in res["customers"].values())


def test_eval_fails_when_an_answer_key_is_wrong(monkeypatch):
    broken = dict(evaluate.CUSTOMERS)
    broken["meridian-retail"] = Customer("meridian-retail", "t", "b", True, frozenset({"GROUP_UNMAPPED"}))
    monkeypatch.setattr(evaluate, "CUSTOMERS", broken)
    res = evaluate.run()
    assert not res["passed"] and not res["customers"]["meridian-retail"]["match"]


def test_eval_fails_when_a_control_is_given_a_fault(monkeypatch):
    broken = dict(evaluate.CUSTOMERS)
    broken["atlas-health"] = Customer("atlas-health", "t", "b", True, frozenset({"TTL_OVER_POLICY"}))
    monkeypatch.setattr(evaluate, "CUSTOMERS", broken)
    assert not evaluate.run()["passed"]
