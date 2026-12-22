import yaml

from billdesk import slo
from billdesk.world import STAGES


def test_budget_left_is_the_unspent_share():
    series = [(1000, 5)] * slo.WINDOW_HOURS
    assert round(slo.budget_left(series, 0.99), 6) == 0.5
    assert slo.budget_left(series, 0.999) < 0


def test_page_needs_both_windows():
    quiet = [(1000, 0)] * slo.WINDOW_HOURS
    assert slo.alert(quiet, 0.99) == "ok"
    assert slo.alert(quiet[:-1] + [(1000, 200)], 0.99) == "page"
    recovered = quiet[:-3] + [(1000, 400), (1000, 400), (1000, 0)]
    assert slo.alert(recovered, 0.99) != "page"


def test_rules_are_valid_yaml_with_one_rule_per_stage_and_window():
    rules = yaml.safe_load(slo.prometheus_rules(STAGES))["groups"][0]["rules"]
    assert len(rules) == len(STAGES) * len(slo.ALERTS)
    assert all("bill_stage_failed_total" in r["expr"] for r in rules)
