"""The change can only be approved when the plan does what the step says and nothing else."""

import copy

import pytest

from reportforecast import engine, plancheck


@pytest.fixture(scope="module")
def estate():
    return engine.load()


def test_every_committed_step_passes(estate):
    for choice in ("tonight", "thursday", "partner"):
        for number, step in enumerate(engine.steps(estate, choice)):
            assert plancheck.check(plancheck.plan_for(choice, number), step["partners"]) == []


def bad(choice="partner", number=1):
    return copy.deepcopy(plancheck.plan_for(choice, number))


def change_of(plan, address):
    return next(r for r in plan["resource_changes"] if r["address"] == address)


def test_deleting_the_old_profile_is_refused():
    plan = bad()
    change_of(plan, 'aws_transfer_profile.ours["old"]')["change"]["actions"] = ["delete"]
    assert any("destroy" in p for p in plancheck.check(plan, ["fir"]))


def test_deleting_the_old_certificate_is_refused():
    plan = bad()
    plan["resource_changes"].append(
        {"address": "aws_transfer_certificate.old", "type": "aws_transfer_certificate",
         "change": {"actions": ["delete"], "before": {}, "after": None}}
    )
    assert any("destroy" in p for p in plancheck.check(plan, ["fir"]))


def test_a_connector_outside_the_step_is_refused():
    assert plancheck.check(bad(), ["birch"])


def test_a_second_change_on_the_connector_is_refused():
    plan = bad()
    change_of(plan, 'aws_transfer_connector.partner["fir"]')["change"]["after"]["url"] = "https://elsewhere.example"
    assert plancheck.check(plan, ["fir"])
