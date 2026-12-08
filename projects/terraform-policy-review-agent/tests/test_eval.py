from tfpolicy import evaluate as ev
from tfpolicy import policies


def test_offline_eval_passes_and_is_reproducible():
    a, b = ev.run(), ev.run()
    assert a == b and a["passed"]
    assert a["overall"]["tp"] == 11 and a["overall"]["fp"] == 0 and a["overall"]["fn"] == 0
    assert a["plans"]["main"]["blocked"] == ["AWS-RDS-001:aws_db_instance.patients"]


def test_eval_can_fail(monkeypatch):
    rule = policies.RULES["AWS-NET-001"]
    monkeypatch.setitem(policies.RULES, "AWS-NET-001",
                        policies.Rule(rule.id, rule.title, rule.severity, rule.domain,
                                      rule.resource_type, lambda r: None, rule.fix))
    res = ev.run()
    assert not res["passed"] and res["per_rule"]["AWS-NET-001"]["recall"] == 0.0


def test_eval_catches_a_false_positive(monkeypatch):
    rule = policies.RULES["AZ-STG-001"]
    monkeypatch.setitem(policies.RULES, "AZ-STG-001",
                        policies.Rule(rule.id, rule.title, rule.severity, rule.domain,
                                      rule.resource_type, lambda r: {"allow_public": True}, rule.fix))
    res = ev.run()
    assert res["per_rule"]["AZ-STG-001"]["fp"] > 0 and not res["passed"]


def test_report_renders():
    assert "Gate: **PASS**" in ev.render(ev.run())
