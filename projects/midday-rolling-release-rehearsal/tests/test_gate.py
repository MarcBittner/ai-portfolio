import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "gate_rule", Path(__file__).parents[1] / "src/rollout/ansible/module_utils/gate_rule.py"
)
gate_rule = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate_rule)


def test_healthy_batch_with_enough_traffic_passes():
    assert gate_rule.decide(requests=120, least=80, alerts=[]) == "pass"


def test_a_firing_alert_stops_the_rollout():
    assert gate_rule.decide(requests=120, least=80, alerts=["NewVersionErrorRate"]) == "fail"


def test_too_little_traffic_is_never_a_pass():
    assert gate_rule.decide(requests=57, least=80, alerts=[]) == "not_enough"


def test_too_little_traffic_decides_nothing_even_with_an_alert():
    assert gate_rule.decide(requests=57, least=80, alerts=["NewVersionErrorRate"]) == "not_enough"
