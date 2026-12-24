"""The sample release, whose answer was worked out on paper before the code existed."""

import json

import pytest

from parkedrun.desk import check
from parkedrun.samples import load

WINDOW = "2026-12-17T18:00:00Z"
FAILS = {
    "gone:format-refs": {"cr-1018", "cr-1022"},
    "payload:render-package": {"cr-1018", "cr-1022", "cr-1031", "cr-1034", "cr-1037", "cr-1040", "cr-1043"},
    "denied:safety-intake-workflow:file-case": {"si-211", "si-212", "si-214", "si-215", "si-216"},
    "shape:plan-step": {"cs-70", "cs-71", "cs-72"},
}


def short(name):
    return "-".join(name.split("-")[:2])


def test_the_plan_is_what_terraform_wrote():
    plan = load("production")[0]
    assert plan["terraform_version"] and plan["format_version"].startswith("1.")
    alias = next(r for r in plan["resource_changes"] if r["address"] == 'aws_lambda_alias.live["plan-step"]')
    assert alias["change"]["after_unknown"]["function_version"] is True


def test_production_holds_for_four_reasons_and_staging_does_not():
    report = check(*load("production"), WINDOW, [])
    assert report["count"]["fails"] == 15 and report["count"]["safe"] == 6 and report["count"]["ends"] == 1
    assert {f["id"]: {short(r) for r in f["runs"]} for f in report["findings"]} == FAILS
    assert [f["newRuns"] for f in report["findings"]] == [[], [], [], []]
    assert check(*load("staging"), WINDOW, [])["verdict"] == "go"


def test_taking_the_advice_until_nothing_is_open_ends_in_go():
    fixes = []
    report = check(*load("production"), WINDOW, fixes)
    while report["verdict"] == "hold":
        finding = next(f for f in report["findings"] if f["open"])
        fixes.append((finding["id"], finding["advice"]))
        assert len(fixes) < 10
        report = check(*load("production"), WINDOW, fixes)
    assert report["count"]["fails"] == 0
    assert len(fixes) == 7  # four causes, and three role lines that the ways out make necessary
    assert report["rollback"]["workflow"]["clean"] and not report["rollback"]["everything"]["clean"]
    assert any("Thu 31 Dec 08:55" in step for step in report["runbook"])


def test_a_later_window_changes_the_advice():
    def advice(window):
        return {f["id"]: f["advice"] for f in check(*load("production"), window, [])["findings"]}

    assert "denied:safety-intake-workflow:file-case" not in advice("2026-12-20T18:00:00Z")
    assert advice(WINDOW)["payload:render-package"] == "beside"
    assert advice("2026-12-30T22:00:00Z") == {"payload:render-package": "wait"}


@pytest.mark.parametrize("name", ["production", "staging"])
def test_samples_belong_together(name):
    plan, _, runs = load(name)
    machines = [r for r in plan["resource_changes"] if r["type"] == "aws_sfn_state_machine"]
    live = [json.loads(m["change"]["before"]["definition"]) for m in machines]
    others = [d for d in runs["definitions"].values() if json.loads(d) not in live]
    assert len(others) == (1 if name == "production" else 0)
