"""The traps, and the 60 cases whose answers were written by hand before the checker."""

import json
import pathlib

import pytest

from vaultcheck.check import check
from vaultcheck.score import answer
from vaultcheck.vary import variant

ROOT = pathlib.Path(__file__).resolve().parent.parent
CASES = json.loads((ROOT / "cases" / "hand.json").read_text())["cases"]
@pytest.mark.parametrize("case", CASES, ids=[f"{c['id']}-{c['why']}" for c in CASES])
def test_case(case):
    assert answer(check(variant(case))) == (case["strangers"], case["services"]), case["why"]


def run(base, *edits):
    return check(variant({"base": base, "edits": list(edits)}))


def test_a_missing_line_is_the_default_open_and_never_off():
    plan = variant({"base": "first-draft", "edits": []})["tf"]["resource_changes"]
    vault = next(r for r in plan if r["type"] == "azurerm_key_vault")["change"]
    assert vault["after"]["public_network_access_enabled"] is None
    assert "public_network_access_enabled" not in vault["after_unknown"]
    assert answer(run("first-draft"))[0] == "2"


@pytest.mark.parametrize("broken", ["empty", "garbage"])
def test_a_broken_plan_is_never_fine(broken):
    result = run("closed-properly", ["break", "tf", broken])
    assert result["verdict"] != "release"
    assert all(s["state"] == "unknown" for s in result["services"])


def test_an_agent_pool_without_a_network_has_no_private_way():
    result = run("closed-properly", ["bicep", "pool-signin-release", {"properties.fabricProfile.networkProfile": None}])
    assert answer(result) == ("0", "FFFFC")


def test_the_live_answer_says_what_putting_the_code_back_does():
    result = run("live")
    assert result["headline"] == (
        "Opened by hand since the last release. "
        "Putting the code back shuts strangers out and cuts off 1 service."
    )
    assert {d["setting"] for d in result["differences"]} >= {"publicNetworkAccess", "virtualNetworkSubnetId"}
    assert not any("provisioningState" in d["setting"] for d in result["differences"])


def test_headlines_of_the_three_code_changes():
    assert run("first-draft")["headline"] == "Do not release. 2 ways in for strangers, 0 of 5 own services cut off."
    assert run("closed-in-a-hurry")["headline"] == (
        "Do not release. 0 ways in for strangers, 2 of 5 own services cut off."
    )
    proper = run("closed-properly")
    assert proper["verdict"] == "release"
    assert [s["file"] for s in proper["order"]].count("sign-in/vault.tf") >= 1
    assert "close" in proper["order"][-1]["title"].lower()


def test_every_finding_points_at_a_real_line():
    for base in ("first-draft", "closed-in-a-hurry", "closed-properly", "live"):
        result = run(base)
        for row in [*result["strangers"], *result["services"]]:
            assert row["evidence"], row
            for piece in row["evidence"]:
                assert piece["line"] >= 1 and piece["text"], piece
