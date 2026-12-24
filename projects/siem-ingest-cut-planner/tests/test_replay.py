"""Cases worked out by hand. One small estate, so every number can be checked on paper."""

import pytest

from cutplanner import model, planner, replay

SOURCES = """
contract:
  renews_in_days: 10
  growth_pct: 0
  current_tier: 200
  budget_tier: 100
  archive_usd_per_gb: 0.1
  tiers: {50: 500, 100: 1000, 200: 2000}
sources:
  - id: aws.cloudtrail
    name: CloudTrail
    strata:
      - name: Secret reads
        gb_per_day: 20
        samples: [{eventName: GetSecretValue, readOnly: true}]
      - name: Describe calls
        gb_per_day: 80
        samples: [{eventName: DescribeInstances, readOnly: true}]
  - id: idp.signin
    name: Sign-ins
    retain: true
    strata:
      - name: Failures
        gb_per_day: 50
        samples: [{result: failure, user: a, ip: 1.1.1.1}]
"""

CUTS = """
proposed: [ro]
cuts:
  - {id: ro, title: Drop read-only, source: aws.cloudtrail, action: drop, where: {readOnly: true}}
  - {id: desc, title: Drop Describe, source: aws.cloudtrail, action: drop,
     where: {"eventName|startswith": Describe}}
  - {id: half, title: Sample failures, source: idp.signin, action: sample, keep_one_in: 2,
     where: {result: failure}}
  - {id: cold, title: Archive failures, source: idp.signin, action: archive, where: {result: failure}}
"""

RULES = """
title: Secret read by a user
level: critical
tags: [attack.t1555]
logsource: {product: aws, service: cloudtrail}
detection:
  selection: {eventName: GetSecretValue}
  condition: selection
tests:
  - name: one read
    events: [{eventName: GetSecretValue, readOnly: true}]
---
title: Two failures
level: high
tags: [attack.t1110]
logsource: {product: idp, service: signin}
detection:
  selection: {result: failure}
  condition: selection
correlation: {type: event_count, group-by: [ip], timespan: 10m, gte: 2}
tests:
  - name: three failures
    events: [{result: failure, ip: 2.2.2.2, _repeat: 3, _step: 10}]
"""


def load(rules=RULES, sources=SOURCES, cuts=CUTS):
    return model.load(rules, sources, cuts)


def status(result, title):
    return next(r for r in result["rules"] if r["title"] == title)


def test_nothing_cut_everything_holds():
    out = replay.evaluate(load(), [])
    assert out["gb_per_day"] == 150
    assert {r["status"] for r in out["rules"]} == {"holds"}


def test_dropping_read_only_events_blinds_the_secret_read_rule_and_says_which_filter():
    out = replay.evaluate(load(), ["ro"])
    assert out["gb_per_day"] == 50
    rule = status(out, "Secret read by a user")
    assert rule["status"] == "lost" and rule["probability"] == 0
    assert rule["evidence"]["cuts"] == ["ro"]
    assert rule["evidence"]["event"]["eventName"] == "GetSecretValue"
    assert out["techniques_dark"] == ["T1555"]


def test_the_narrow_filter_saves_less_and_keeps_the_rule():
    out = replay.evaluate(load(), ["desc"])
    assert out["gb_per_day"] == 70
    assert status(out, "Secret read by a user")["status"] == "holds"


def test_sampling_is_a_probability_not_a_yes():
    # Three events each kept with 1/2, two needed: P = 3 * 1/8 + 1/8 = 0.5.
    rule = status(replay.evaluate(load(sources=SOURCES.replace("retain: true", "retain: false")), ["half"]),
                  "Two failures")
    assert rule["status"] == "lost"
    assert rule["probability"] == pytest.approx(0.5)


def test_archive_takes_the_events_away_from_real_time_rules_but_prices_them():
    out = replay.evaluate(load(), ["cold"])
    assert out["gb_per_day"] == 100
    assert out["archived_gb_per_day"] == 50
    assert out["archive_usd_per_year"] == pytest.approx(50 * 365 * 0.1)
    assert status(out, "Two failures")["status"] == "lost"


def test_retained_source_may_not_be_sampled():
    out = replay.evaluate(load(), ["half"])
    assert out["retention_breaks"] == ["half"]


def test_planner_picks_the_cut_that_loses_nothing():
    plan = planner.plan(load(), target=80)
    assert plan["selected"] == ["desc"]
    assert plan["met"] and plan["lost"] == []


def test_planner_names_the_cheapest_loss_when_the_target_needs_one():
    # 140 GB must go: read-only (100) plus archive (50) is the only way there.
    plan = planner.plan(load(), target=10)
    assert plan["met"]
    assert sorted(plan["selected"]) == ["cold", "ro"]
    assert sorted(plan["lost"]) == ["Secret read by a user", "Two failures"]
    assert plan["lowest_without_loss"] == 70
    # 90 GB must go: read-only alone loses the critical rule (weight 8x2),
    # Describe plus archive (130 GB) loses only the high one (4x2).
    plan = planner.plan(load(), target=60)
    assert sorted(plan["selected"]) == ["cold", "desc"]
    assert plan["lost"] == ["Two failures"]


def test_planner_says_when_no_cut_reaches_the_target():
    only = "cuts: [{id: desc, source: aws.cloudtrail, action: drop, where: {'eventName': DescribeInstances}}]"
    plan = planner.plan(load(cuts=only), target=5)
    assert not plan["met"] and plan["gb_per_day"] == 70


def test_a_rule_without_a_test_blocks_the_cuts_on_its_source_until_one_is_added():
    untested = RULES + """
---
title: Unproven trail rule
level: low
logsource: {product: aws, service: cloudtrail}
detection:
  selection: {eventName: StopLogging}
  condition: selection
"""
    out = replay.evaluate(load(rules=untested), ["desc"])
    assert status(out, "Unproven trail rule")["status"] == "unproven"
    assert "Unproven trail rule" in out["not_cleared"]
    assert planner.plan(load(rules=untested), target=80)["not_cleared"] == ["Unproven trail rule"]
    tested = untested + "tests: [{name: stop, events: [{eventName: StopLogging, readOnly: false}]}]\n"
    plan = planner.plan(load(rules=tested), target=80)
    assert plan["selected"] == ["desc"] and plan["not_cleared"] == []


def test_a_rule_that_already_fails_is_not_blamed_on_the_cut():
    broken = RULES.replace("selection: {eventName: GetSecretValue}", "selection: {event_name: GetSecretValue}")
    out = replay.evaluate(load(rules=broken), ["ro"])
    assert status(out, "Secret read by a user")["status"] == "failing"
    assert "Secret read by a user" not in out["lost"]


def test_trimming_a_field_used_to_exclude_noise_turns_the_rule_noisy():
    rules = """
title: Shell from a web server
level: high
logsource: {product: aws, service: cloudtrail}
detection:
  selection: {eventName: GetSecretValue}
  known: {agent: backup}
  condition: selection and not known
tests:
  - name: attack
    events: [{eventName: GetSecretValue, agent: curl}]
  - name: nightly backup stays quiet
    expect: quiet
    events: [{eventName: GetSecretValue, agent: backup}]
"""
    cuts = "cuts: [{id: t, title: Trim agent, source: aws.cloudtrail, action: trim, fields: [agent]}]"
    out = replay.evaluate(load(rules=rules, cuts=cuts), ["t"])
    assert status(out, "Shell from a web server")["status"] == "noisy"
    assert out["gb_per_day"] == 150  # the samples carry no agent field, so trimming it saves nothing


def test_value_count_counts_distinct_values_inside_the_window():
    rules = """
title: Spray
logsource: {product: idp, service: signin}
detection:
  selection: {result: failure}
  condition: selection
correlation: {type: value_count, field: user, group-by: [ip], timespan: 1m, gte: 3}
tests:
  - name: three users in a minute
    events: [{result: failure, ip: x, user: u, _repeat: 3, _step: 20, _vary: user}]
  - name: three users over an hour
    expect: quiet
    events: [{result: failure, ip: x, user: u, _repeat: 3, _step: 1200, _vary: user}]
"""
    assert replay.evaluate(load(rules=rules), [])["rules"][0]["status"] == "holds"


@pytest.mark.parametrize("field,text,needle", [
    ("rules", "title: x\nlogsource: {product: a, service: b}\ndetection: {condition: nothing}", "nothing"),
    ("rules", "title: x\nlogsource: {product: a, service: b}\ndetection: {s: {'a|re': x}, condition: s}",
     "re"),
    ("rules", "a: &a [1]\nb: *a", "alias"),
    ("rules", "][", "YAML"),
    ("sources", "contract: {}", "contract"),
    ("cuts", "cuts: [{id: a, title: a, source: nowhere, action: drop}]", "nowhere"),
    ("cuts", "cuts: [{id: a, title: a, source: aws.cloudtrail, action: sample}]", "keep_one_in"),
])
def test_bad_input_is_named_not_crashed_on(field, text, needle):
    with pytest.raises(model.InputError) as err:
        load(**{field: text})
    assert needle in str(err.value)


def test_the_only_detector_of_a_technique_counts_double():
    twin = RULES + """
---
title: Second secret rule
level: critical
tags: [attack.t1555]
logsource: {product: aws, service: cloudtrail}
detection:
  selection: {eventName: GetSecretValue}
  condition: selection
tests: [{name: one read, events: [{eventName: GetSecretValue}]}]
"""
    weights = {r["title"]: r["weight"] for r in replay.evaluate(load(rules=twin), [])["rules"]}
    assert weights == {"Secret read by a user": 8, "Second secret rule": 8, "Two failures": 8}
    alone = {r["title"]: r["weight"] for r in replay.evaluate(load(), [])["rules"]}
    assert alone["Secret read by a user"] == 16
