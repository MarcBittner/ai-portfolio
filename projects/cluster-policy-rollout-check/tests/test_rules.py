"""The policy language, one case per line, each worked out by hand from the published rules."""

import random
import time

import pytest

from policy_rollout.matcher import PatternNotSupported, full_match, start_budget
from policy_rollout.rules import PASS, REFUSED, UNKNOWN, judge, parse_definition
from policy_rollout.transition import widen

JOB = {"node_type_id": "i3.xlarge", "num_workers": 4, "custom_tags": {"CostCenter": "CC-1234"}}


def states(definition, spec, **kw):
    return {v.path: v.state for v in judge(parse_definition(definition), spec, **kw) if v.state != PASS}


@pytest.mark.parametrize(
    "rule, spec, state",
    [
        # a limit makes the field required, unless it is optional
        ({"type": "regex", "pattern": "CC-[0-9]{4}"}, {}, REFUSED),
        ({"type": "regex", "pattern": "CC-[0-9]{4}", "isOptional": True}, {}, PASS),
        ({"type": "unlimited"}, {}, REFUSED),
        ({"type": "unlimited", "isOptional": True}, {}, PASS),
        # a default is only used when the job asks for defaults
        ({"type": "allowlist", "values": ["CC-1"], "defaultValue": "CC-1"}, {}, REFUSED),
        (
            {"type": "allowlist", "values": ["CC-1"], "defaultValue": "CC-1"},
            {"apply_policy_default_values": True},
            PASS,
        ),
        # a fixed value is filled in when the field is left out, and refused when it differs
        ({"type": "fixed", "value": "CC-1"}, {}, PASS),
        ({"type": "fixed", "value": "CC-1"}, {"custom_tags": {"CostCenter": "CC-2"}}, REFUSED),
        # the pattern has to match the whole value
        ({"type": "regex", "pattern": "CC-[0-9]{4}"}, {"custom_tags": {"CostCenter": "CC-12345"}}, REFUSED),
        ({"type": "forbidden"}, {"custom_tags": {"CostCenter": "x"}}, REFUSED),
        ({"type": "forbidden"}, {}, PASS),
        ({"type": "blocklist", "values": ["x"]}, {"custom_tags": {"CostCenter": "x"}}, REFUSED),
        ({"type": "blocklist", "values": ["x"]}, {"custom_tags": {"CostCenter": "y"}}, PASS),
        ({"type": "something-new"}, {}, UNKNOWN),
    ],
)
def test_each_rule_type(rule, spec, state):
    got = states({"custom_tags.CostCenter": rule}, spec)
    assert got == ({} if state == PASS else {"custom_tags.CostCenter": state})


@pytest.mark.parametrize("workers, state", [(16, PASS), (17, REFUSED), (1, REFUSED), (2, PASS), ("12", PASS)])
def test_range_includes_both_ends(workers, state):
    rule = {"autoscale.max_workers": {"type": "range", "minValue": 2, "maxValue": 16}}
    got = states(rule, {"autoscale": {"min_workers": 1, "max_workers": workers}})
    assert got == ({} if state == PASS else {"autoscale.max_workers": state})


def test_fixed_boolean_equals_its_text():
    assert states({"enable_elastic_disk": {"type": "fixed", "value": True}}, {"enable_elastic_disk": "true"}) == {}


def test_spark_conf_key_with_dots():
    rule = {"spark_conf.spark.databricks.cluster.profile": {"type": "forbidden"}}
    spec = {"spark_conf": {"spark.databricks.cluster.profile": "singleNode"}}
    assert states(rule, spec) == {"spark_conf.spark.databricks.cluster.profile": REFUSED}


def test_wildcard_covers_each_element_and_an_index_wins_over_it():
    rule = {
        "init_scripts.*.volumes.destination": {"type": "regex", "pattern": "/Volumes/ops/.*"},
        "init_scripts.0.volumes.destination": {"type": "fixed", "value": "/Volumes/first.sh"},
    }
    spec = {
        "init_scripts": [
            {"volumes": {"destination": "/Volumes/first.sh"}},
            {"volumes": {"destination": "/Volumes/ops/a.sh"}},
            {"volumes": {"destination": "/Volumes/other/b.sh"}},
        ]
    }
    assert states(rule, spec) == {"init_scripts.2.volumes.destination": REFUSED}


def test_cluster_type_is_the_kind_of_compute():
    rule = {"cluster_type": {"type": "fixed", "value": "job"}}
    assert states(rule, JOB) == {}
    assert states(rule, JOB, cluster_type="all-purpose") == {"cluster_type": REFUSED}


def test_what_the_platform_fills_in_is_not_guessed():
    assert states({"driver_node_type_id": {"type": "allowlist", "values": ["a"]}}, JOB) == {
        "driver_node_type_id": UNKNOWN
    }
    assert states({"node_type_id": {"type": "allowlist", "values": ["a"]}}, {"instance_pool_id": "p"}) == {
        "node_type_id": UNKNOWN
    }
    assert states({"dbus_per_hour": {"type": "range", "maxValue": 10}}, JOB) == {"dbus_per_hour": UNKNOWN}


def test_alias_in_the_list_is_not_resolved():
    rule = {"spark_version": {"type": "allowlist", "values": ["auto:latest-lts"]}}
    assert states(rule, {"spark_version": "15.4.x-scala2.12"}) == {"spark_version": UNKNOWN}
    assert states(rule, {"spark_version": "auto:latest-lts"}) == {}


@pytest.mark.parametrize(
    "pattern, text, match",
    [
        (r"1[4-7]\.[0-9]+\.x-scala2\.1[23]", "15.4.x-scala2.12", True),
        (r"1[4-7]\.[0-9]+\.x-scala2\.1[23]", "13.3.x-scala2.12", False),
        (r"(dev|test)-\w+", "test-a_1", True),
        (r"[^a-c]+", "xyz", True),
        (r"[^a-c]+", "xbz", False),
        (r"a{2,3}", "aaaa", False),
        (r"a{2,3}", "aaa", True),
        (r"^CC-\d*$", "CC-", True),
        (r"", "", True),
    ],
)
def test_matcher(pattern, text, match):
    assert full_match(pattern, text) is match


def test_matcher_does_not_backtrack():
    start = time.monotonic()
    assert full_match("(a+)+b", "a" * 900) is False
    assert time.monotonic() - start < 1


def test_one_check_gets_a_fixed_amount_of_matching():
    start_budget()
    start = time.monotonic()
    with pytest.raises(PatternNotSupported, match="too much work"):
        for n in range(100_000):
            full_match("(a?){150}", "a" * 140 + str(n))
    assert time.monotonic() - start < 20
    start_budget()
    assert full_match("a", "a")


@pytest.mark.parametrize("pattern", [r"(a)\1", r"a(?=b)", "(", "a{9999}", "((){500}){500}", "x" * 5000])
def test_matcher_refuses_what_it_cannot_judge(pattern):
    with pytest.raises(PatternNotSupported):
        full_match(pattern, "a")


def _random_rule(rng):
    values = ["a", "b", "c", "d"]
    some = rng.sample(values, 2)
    return rng.choice(
        [
            None,
            {"type": "fixed", "value": some[0]},
            {"type": "allowlist", "values": some},
            {"type": "allowlist", "values": some, "isOptional": True},
            {"type": "blocklist", "values": some},
            {"type": "regex", "pattern": "[ab]"},
            {"type": "forbidden"},
            {"type": "unlimited"},
            {"type": "range", "minValue": rng.randint(0, 3), "maxValue": rng.randint(4, 9)},
            {"type": "range", "maxValue": rng.randint(4, 9), "isOptional": True},
        ]
    )


def test_a_widened_rule_admits_what_either_rule_admits():
    rng = random.Random(419)
    compared = 0
    for _ in range(4000):
        old, new = _random_rule(rng), _random_rule(rng)
        value = rng.choice([None, "a", "b", "c", "d", 1, 5, 9])
        spec = {} if value is None else {"k": value}

        def passes(rule, spec=spec):
            return states({} if rule is None else {"k": rule}, spec) == {}

        if passes(old) or passes(new):
            compared += 1
            assert passes(widen(old, new)), (old, new, value)
    assert compared > 1500


def test_widen_by_hand():
    old = {"type": "allowlist", "values": ["i3", "m5"]}
    new = {"type": "allowlist", "values": ["m5", "m7"]}
    assert widen(old, new) == {"type": "allowlist", "values": ["m5", "m7", "i3"]}
    assert widen({"type": "range", "maxValue": 40}, {"type": "range", "maxValue": 16}) == {
        "type": "range",
        "maxValue": 40,
    }
    # there was no rule before, so nothing may be refused yet
    assert widen(None, {"type": "regex", "pattern": "CC"}) == {"type": "unlimited", "isOptional": True}
