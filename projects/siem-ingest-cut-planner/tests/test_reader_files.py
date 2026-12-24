"""What a reader's own files can get wrong. A silent misreading here would clear a cut that blinds a rule."""

import itertools
import random

import pytest
from fastapi.testclient import TestClient
from test_replay import CUTS, RULES, SOURCES, load, status

from cutplanner import model, planner, replay, sigma
from cutplanner.main import app, sample

client = TestClient(app)


@pytest.mark.parametrize("key,pattern,value,hit", [
    ("f|contains", "vssadmin*shadows", "cmd /c vssadmin.exe delete shadows /all", True),
    ("f|startswith", "C:\\Users\\\\?\\", "c:\\users\\a\\x.dll", True),
    ("f|endswith", "\\temp\\\\*.exe", "C:\\temp\\a.exe", True),
    ("f", "a[1]*", "a[1]b", True),
    ("f", "a[1]*", "a1b", False),
    ("f", "100\\*", "100*", True),
    ("f", "100\\*", "1000", False),
    ("f", "C:\\t\\\\*", "C:\\t\\x", True),
    ("f|contains", "\\Users\\", "C:\\Users\\Public", True),
])
def test_wildcards_mean_what_sigma_says(key, pattern, value, hit):
    assert sigma.matches({key: pattern}, {"f": value}) is hit


@pytest.mark.parametrize("field,old,new,needle", [
    ("cuts", "where: {readOnly: true}", "were: {readOnly: true}", "were"),
    ("cuts", "title: Drop read-only", "title: Drop read-only, list and watch", "list and watch"),
    ("sources", "retain: true", 'retain: "true"', "retain"),
    ("sources", "retain: true", "retian: true", "retian"),
    ("sources", "user: a,", "user: .nan,", "YAML"),
    ("sources", "growth_pct: 0", "growth: 0", "growth"),
    ("sources", "tiers: {50: 500", "tiers: {²: 500", "whole GB"),
    ("rules", "selection: {result: failure}", "selection: {result: failure}\n  timeframe: 5m", "timeframe"),
    ("rules", "gte: 2}", "gte: 2, lt: 9}", "lt"),
    ("rules", "group-by: [ip]", "group-by: [ip], field: [a]", "field"),
    ("rules", "_step: 10", "_step: 10, _vary: [a]", "_vary"),
    ("rules", "{result: failure}", "{'result|gte': many}", "number"),
    ("rules", "{result: failure}", "{'result|contains|endswith': a}", "one of"),
])
def test_a_file_that_would_be_misread_is_refused_by_name(field, old, new, needle):
    text = {"rules": RULES, "sources": SOURCES, "cuts": CUTS}[field]
    assert old in text
    with pytest.raises(model.InputError) as err:
        load(**{field: text.replace(old, new)})
    assert needle in str(err.value)


def test_a_rule_may_name_its_log_source_by_category():
    rules = RULES.replace("{product: aws, service: cloudtrail}", "{product: aws, category: cloudtrail}")
    assert status(replay.evaluate(load(rules=rules), []), "Secret read by a user")["status"] == "holds"


def test_a_broken_rule_says_which_field_its_test_event_lacks():
    broken = RULES.replace("selection: {eventName: GetSecretValue}", "selection: {event_name: GetSecretValue}")
    rule = status(replay.evaluate(load(rules=broken), []), "Secret read by a user")
    assert "event_name" in rule["note"]


def test_a_sampled_count_says_what_the_rule_needs_and_what_is_left():
    rule = status(replay.evaluate(load(), ["half"]), "Two failures")
    assert rule["evidence"]["needs"] == "2 events within 10m for the same ip"
    assert rule["evidence"]["expected_events"] == 1.5


def test_every_sample_filter_keeps_its_whole_title():
    cuts = client.post("/api/review", json={}).json()["cuts"]
    assert "Drop all get, list and watch" in [c["title"] for c in cuts]


def test_the_headline_does_not_claim_a_broken_rule_fires():
    out = client.post("/api/plan", json={}).json()
    assert any(r["status"] == "failing" for r in out["result"]["rules"])
    assert out["verdict"]["headline"] == "Clear to apply: no working detection is lost"


def test_no_filter_ticked_is_not_called_a_cut():
    out = client.post("/api/review", json={"selected": [], "tier": 4000}).json()
    assert out["verdict"]["headline"].startswith("No cut needed")


def test_the_filter_file_of_a_refused_cut_says_so():
    text = client.post("/api/record", json={}).json()["config"]
    assert text.startswith("# Do not apply")


def test_a_file_over_the_limit_is_explained_in_plain_words():
    error = client.post("/api/review", json={"rules": "x" * 300_000}).json()["error"]
    assert error == "rules: larger than 200 KB"


def test_the_plan_equals_a_brute_force_search_of_every_mix():
    """Random small estates: no mix of allowed filters may beat the plan on loss, then on filter count."""
    rng = random.Random(3)
    base = sample()
    full = model.load(base["rules"], base["sources"], base["cuts"])
    for _ in range(12):
        cuts = rng.sample(full.cuts, 7)
        ws = model.Workspace(full.contract, full.sources, cuts, [], full.rules)
        sources = {s["id"]: s for s in ws.sources}
        weight = replay.working(ws)[1]
        target = rng.uniform(2300, 3600)
        best = None
        for size in range(8):
            for combo in itertools.combinations(cuts, size):
                if any(replay.forbidden(c, sources[c["source"]]) for c in combo):
                    continue
                out = replay.evaluate(ws, [c["id"] for c in combo])
                if out["gb_per_day"] <= target:
                    loss = sum(weight[t] for t in out["lost"] + out["not_cleared"])
                    best = min(best or (loss, size), (loss, size))
        plan = planner.plan(ws, target)
        assert plan["met"] == (best is not None)
        if best:
            assert (sum(weight[t] for t in plan["lost"] + plan["not_cleared"]), len(plan["selected"])) == best


def test_the_record_rounds_like_the_page():
    # 3,635 less 620, 410, 180, 400, 40.5 and 140 is 1,844.5. The page shows 1,845.
    assert "1,845 after" in client.post("/api/record", json={}).json()["record"]
