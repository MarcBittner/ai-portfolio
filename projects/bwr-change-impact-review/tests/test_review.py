from itertools import product

import pytest

from bwrchange import model


def statuses(design):
    return {r["id"]: r["status"] for r in model.review(design)["requirements"]}


def test_trip_logic_needs_both_trip_systems():
    for a1, a2, b1, b2 in product((False, True), repeat=4):
        assert model.scram({"A1": a1, "A2": a2, "B1": b1, "B2": b2}) == ((a1 or a2) and (b1 or b2))


def test_installed_design_meets_everything():
    result = model.review(model.BASELINE)
    assert result["verdict"] == "baseline"
    assert {f["result"] for f in result["failures"]} == {"tolerated"}
    assert set(statuses(model.BASELINE).values()) == {"unchanged"}
    assert not any(q["yes"] for q in result["screening"])


@pytest.mark.parametrize(
    "package,broken",
    [
        ("CP-101", {"PLT-1", "RPS-3", "RPS-3.1", "RPS-4"}),
        ("CP-102", {"PLT-1", "RPS-1", "RPS-1.1"}),
        ("CP-103", {"PLT-1", "RPS-2", "RPS-1.1"}),
        ("CP-104", {"PLT-1", "RPS-5", "RPS-1.3"}),
        ("CP-101R", set()),
    ],
)
def test_packages(package, broken):
    got = statuses(model.PACKAGES[package]["design"])
    assert {k for k, v in got.items() if v == "not met"} == broken


def test_shared_card_in_one_trip_system_defeats_scram():
    rows = model.single_failures(model.PACKAGES["CP-102"]["design"])
    assert {(r["component"], r["mode"]) for r in rows if r["result"] == "defeats scram"} == {
        ("Card 1", "stuck"),
        ("Card 2", "stuck"),
    }


def test_shared_supply_across_trip_systems_scrams_the_plant():
    rows = model.single_failures(model.PACKAGES["CP-103"]["design"])
    assert [r["result"] for r in rows if r["mode"] == "lost"] == ["causes scram", "causes scram"]


def test_hold_on_power_loss_defeats_scram_only_when_a_trip_system_shares_it():
    shared = {"A1": "S1", "A2": "S1", "B1": "S2", "B2": "S3"}
    design = model.Design(power=shared, power_loss="hold")
    assert any(r["result"] == "defeats scram" for r in model.single_failures(design))


def test_revised_package_still_needs_an_evaluation_and_retest():
    result = model.review(model.PACKAGES["CP-101R"]["design"])
    assert result["verdict"] == "evaluate"
    assert result["response_ms"] == model.LIMIT_MS
    assert "Test VT-031" in result["reverify"]
