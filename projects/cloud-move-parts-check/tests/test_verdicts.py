"""One test for each row of the written table: which part, which choice, which verdict."""

import pytest

from cloudmove.parts import DEFAULTS

ROWS = [
    # part, choice made, verdict, behaves differently
    ("app", {}, "as-is", False),
    ("rollout", {}, "as-is", False),
    ("cluster", {}, "module", False),
    ("network", {}, "module", False),
    ("database", {}, "module", False),
    ("database", {"database": "cnpg"}, "as-is", False),
    ("files", {}, "module", True),
    ("queue", {}, "module", True),
    ("queue", {"queue": "nats"}, "as-is", False),
    ("queue", {"queue": "eventbridge"}, "only", False),
    ("secret", {}, "module", False),
    ("access", {}, "module", False),
    ("signin", {}, "as-is", False),
    ("signin", {"signin": "cognito"}, "only", False),
]


def row(view, part):
    return next(p for p in view["parts"] if p["id"] == part)


@pytest.mark.parametrize("part,change,verdict,differs", ROWS)
def test_row(catalog, part, change, verdict, differs):
    found = row(catalog.compare({**DEFAULTS, **change}), part)
    assert found["verdict"] == verdict
    assert bool(found["differs"]) is differs


def test_every_part_has_a_row(catalog):
    assert {p["id"] for p in catalog.compare(DEFAULTS)["parts"]} == {r[0] for r in ROWS}


def test_counts_add_up(catalog):
    view = catalog.compare(DEFAULTS)
    assert view["counts"] == {"as-is": 3, "module": 7, "only": 0}
    assert view["refusals"] == []
    for part in view["parts"]:
        assert part["sides"]["aws"]["lines"] > 0 and part["sides"]["gcp"]["lines"] > 0


def test_every_planned_resource_belongs_to_a_part(catalog):
    ids = {p["id"] for p in catalog.compare(DEFAULTS)["parts"]}
    for cloud, plans in catalog.plans.items():
        for plan in plans.values():
            for resource in plan["resources"]:
                assert resource["name"].split("_")[0] in ids, (cloud, resource["address"])


def test_cloud_only_is_refused_by_the_other_plan(catalog):
    view = catalog.compare({**DEFAULTS, "queue": "eventbridge"})
    assert view["plans"]["aws"]["ok"] and not view["plans"]["gcp"]["ok"]
    assert "no Google Cloud resources" in view["plans"]["gcp"]["error"]
    assert row(view, "queue")["sides"]["gcp"]["resources"] == []
    refusal = view["refusals"][0]
    assert (refusal["part"], refusal["replacement"]) == ("queue", "nats")
    assert refusal["reason"] and refusal["source"].startswith("https://")


def test_replacement_lets_both_plans_through(catalog):
    for change in ({"queue": "nats"}, {"signin": "keycloak"}):
        view = catalog.compare({**DEFAULTS, **change})
        assert view["plans"]["aws"]["ok"] and view["plans"]["gcp"]["ok"]
        assert view["refusals"] == []


def test_the_difference_comes_from_the_plans(catalog):
    """Take the retention policy out of the Google plan and the warning goes."""
    import copy

    changed = copy.deepcopy(catalog)
    for plan in changed.plans["gcp"].values():
        for resource in plan["resources"]:
            if resource["type"] == "google_storage_bucket":
                resource["values"]["retention_policy"] = []
    assert not row(changed.compare(DEFAULTS), "files")["differs"]
