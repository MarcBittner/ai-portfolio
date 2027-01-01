"""The checker against the answers written down before it existed, then the failure and recovery."""

import ast
from pathlib import Path

from cutoff import engine, score

SRC = Path(__file__).parents[1] / "src" / "cutoff"


def verdict(result, client, account):
    return next(a for a in result["clients"][client]["accounts"] if a["account"] == account)


def test_checker_never_opens_the_answer_key():
    for name in ("engine.py", "etype.py"):
        assert "answer_key" not in (SRC / name).read_text()
        imports = [n for n in ast.walk(ast.parse((SRC / name).read_text()))
                   if isinstance(n, ast.ImportFrom)]
        assert all(n.module != "score" for n in imports)


def test_against_the_key():
    result = score.score(engine.check(1))
    assert result["accounts"] >= 140
    assert result["wrong_fine"] == 0
    assert (result["wrong_stops"], result["wrong_not_known"]) == (0, 0), result["wrong"]


def test_traps():
    result = engine.check(1)
    assert verdict(result, "oakline", "svc-backup")["verdict"] == "stops"
    assert verdict(result, "riverside", "svc-backup")["verdict"] == "works"
    assert verdict(result, "oakline", "svc-edi")["verdict"] == "works"
    assert verdict(result, "harbor", "svc-oldclaims")["verdict"] == "works"
    assert verdict(result, "harbor", "svc-trainingapp")["verdict"] == "not_seen"
    assert verdict(result, "riverside", "svc-payroll")["verdict"] == "stops"
    assert verdict(result, "pinecrest", "svc-taxfile")["verdict"] == "works"
    assert verdict(result, "lakeview", "LA-PLOTTER$")["verdict"] == "not_known"
    assert verdict(result, "lakeview", "LA-PRINTER2$")["verdict"] == "works"


def test_no_warning_is_not_no_problem():
    result = engine.check(1)
    silent = [i for c in result["clients"].values() for i in c["stops"] if not i["warned"]]
    assert result["summary"]["silent"] == len(silent) > 0
    assert result["clients"]["summit"]["warnings_possible"] is False
    assert result["summary"]["no_warning_clients"] == 3


def test_false_alarms():
    summary = engine.check(1)["summary"]
    assert summary["seen_old"] > 10 * summary["seen_old_stops"] / 2
    assert summary["seen_old"] > summary["seen_old_stops"]


def test_three_choices():
    first, second, third = (engine.check(n) for n in (1, 2, 3))
    assert [first["clients"][c]["answer"] for c in first["clients"]] == [
        "Go", "Go", "Fix first", "Fix first", "Not known", "Hold"]
    assert second["clients"]["oakline"]["answer"] == "Go"
    assert second["clients"]["riverside"]["answer"] == "Not known"
    assert second["clients"]["lakeview"]["answer"] == "Not known"
    assert [third["clients"][c]["answer"] for c in third["clients"]] == ["Go"] * 5 + ["Hold"]
    assert verdict(third, "riverside", "RV-LABSCAN$")["verdict"] == "exception"
    assert third["summary"]["ready"] == 5
    assert third["summary"]["exceptions"] == 1
    for run in (first, second, third):
        assert run["clients"]["summit"]["answer"] == "Hold"
        assert run["clients"]["summit"]["stops"]


def test_waves():
    waves = engine.check(3)["waves"]
    assert len(waves) == 3
    placed = [c for w in waves for c in w["clients"]]
    assert sorted(placed) == ["harbor", "lakeview", "oakline", "pinecrest", "riverside"]
    for wave in waves:
        spots = [s for c in wave["clients"] for s in engine.check(3)["clients"][c]["weak_spots"]]
        assert len(spots) == len(set(spots))
    assert waves[0]["date"] == "2027-01-12"
