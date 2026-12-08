import json

import pytest

from rollout_kit import hook
from rollout_kit.data import REPOS
from rollout_kit.explain import template
from rollout_kit.rulegen import keyword_rule
from rollout_kit.scan import DEFAULT_RULES, ManifestError, parse_manifest, scan_repo, validate_rule
from rollout_kit.tune import score, tuned


def test_parse_requirements_marks_dev_and_skips_noise():
    got = parse_manifest("# c\n-r other.txt\nFoo[x]==1.2  # dev\nbar>=2.0\nbaz\n", "pypi")
    assert got == [("foo", "1.2", True), ("bar", "2.0", False), ("baz", "", False)]


def test_parse_package_json_strips_ranges():
    got = parse_manifest('{"dependencies":{"a":"^1.2.3"},"devDependencies":{"b":"~2.0.0"}}', "npm")
    assert got == [("a", "1.2.3", False), ("b", "2.0.0", True)]


@pytest.mark.parametrize("text,eco", [("", "pypi"), ("{nope", "npm"), ("!!!", "pypi")])
def test_bad_manifest_is_refused(text, eco):
    with pytest.raises(ManifestError):
        parse_manifest(text, eco)


def test_verdicts_follow_rules():
    r = REPOS["payments-api"]
    rep = scan_repo("payments-api", r["manifest"], r["eco"], DEFAULT_RULES)
    by = {x["name"]: x for x in rep["rows"]}
    assert by["reqeusts"]["verdict"] == "block" and "typosquat" in by["reqeusts"]["hits"]
    assert by["pyyaml-ext"]["verdict"] == "block"
    assert by["requests"]["verdict"] == "ok"
    assert by["kombu-mini"]["transitive"] and by["kombu-mini"]["via"] == "celery-lite"


def test_unknown_package_is_not_scored():
    rep = scan_repo("x", "mystery-lib==1.0\nrequests==2.32.3", "pypi", DEFAULT_RULES)
    assert rep["unknown"] == ["mystery-lib"] and len(rep["rows"]) == 1


def test_rule_validation_rejects_unknown_field_op_and_types():
    ok = {"id": "my_rule", "action": "warn", "when": [{"field": "copyleft", "op": "==", "value": True}]}
    assert validate_rule(ok)["custom"] is True
    for bad in [
        {**ok, "when": [{"field": "eval", "op": "==", "value": True}]},
        {**ok, "when": [{"field": "copyleft", "op": "~", "value": True}]},
        {**ok, "when": [{"field": "copyleft", "op": ">", "value": True}]},
        {**ok, "when": [{"field": "downloads", "op": "<", "value": "9"}]},
        {**ok, "action": "delete"}, {**ok, "id": "X"}, {**ok, "when": []}, "nope",
    ]:
        with pytest.raises(ValueError):
            validate_rule(bad)


def test_tuning_numbers_and_honest_miss():
    s = score(tuned(DEFAULT_RULES))
    assert s["missed"] == ["web-dashboard/tinyid"]
    assert s["false_attention"] == ["web-dashboard/color-utils"]
    assert s["tuned"]["recall"] < 1 and s["noise_cut"] > 0.5
    assert s["baseline"]["precision"] < s["tuned"]["precision"]


def test_customer_rule_closes_the_gap():
    rule = validate_rule(keyword_rule("Anything copyleft in a repo we ship to customers needs a ticket."))
    s = score(tuned(DEFAULT_RULES + [rule]))
    assert s["missed"] == [] and s["tuned"]["recall"] == 1.0


def test_allowlist_and_dev_suppression():
    rows = {r["key"]: r for r in tuned(DEFAULT_RULES)}
    assert rows["payments-api/pdf-render-lite/copyleft"]["bucket"] == "suppressed"
    assert rows["web-dashboard/webpack-plug/critical_cve"]["bucket"] == "suppressed"
    assert rows["web-dashboard/httpclient-js/critical_cve"]["bucket"] == "page"


def test_keyword_rules():
    assert keyword_rule("Warn on any dependency with fewer than 1,000 weekly downloads")["when"][0]["value"] == 1000
    assert keyword_rule("make coffee") is None


def test_template_mentions_fix_version():
    r = REPOS["web-dashboard"]
    row = next(x for x in scan_repo("web-dashboard", r["manifest"], r["eco"], DEFAULT_RULES)["rows"]
               if x["name"] == "httpclient-js")
    assert "0.27.3" in template(row)


def test_webhook_signature_replay_and_tamper():
    rx = hook.Receiver()
    a = {"repo": "r", "pkg": "p", "rule": "x", "bucket": "page", "why": "w"}
    body = hook.payload(a, "d1")
    assert rx.receive(body, hook.sign(body), "d1")[0] == 200
    assert rx.receive(body, hook.sign(body), "d1")[1]["status"] == "duplicate"
    assert rx.receive(body.replace(b'"p"', b'"q"'), hook.sign(body), "d2")[0] == 401
    assert rx.receive(body, "", "d1")[0] == 401
    assert json.loads(body)["id"] == "d1" and len(rx.outbox) == 1
