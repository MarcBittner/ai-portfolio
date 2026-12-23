import random

import pytest
from fastapi.testclient import TestClient

from lotreason import check, reason, rules
from lotreason.api import app
from lotreason.data import CHAMBERS, GRADES
from lotreason.excursion import chambers, commonality

client = TestClient(app)


def verdicts(cd=None, added=()):
    lots = reason.evaluate(cd or {}, rules.priorities(list(added)))
    return {x["lot_id"]: x for x in lots}


def test_only_the_drifting_chamber_is_in_excursion():
    assert [c["chamber"] for c in chambers() if c["excursion"]] == ["ETCH-2A"]


def test_the_drifting_chamber_leads_the_failing_lots():
    top = commonality(reason.with_measurements({}))[0]
    assert (top["chamber"], top["lift"]) == ("ETCH-2A", 1.33)


def test_every_decision_kind_appears():
    lots = verdicts()
    assert lots["L-4101"]["verdict"] == "release"
    assert lots["L-4102"]["verdict"] == "hold"
    assert lots["L-4105"]["verdict"] == "conflict"
    assert lots["L-4107"]["verdict"] == "rework"
    assert lots["L-4104"]["verdict"] == "measure"


def test_exception_defeats_the_general_rule():
    proof = {p["rule"]: p for p in verdicts()["L-4103"]["proof"]}
    assert proof["R2"]["defeated_by"] == ["R3"]
    assert verdicts()["L-4103"]["verdict"] == "release"


def test_missing_measurement_blocks_the_exception_until_recorded():
    assert verdicts()["L-4108"]["verdict"] == "hold"
    assert verdicts({"L-4108": 300})["L-4108"]["verdict"] == "release"
    assert verdicts({"L-4108": 340})["L-4108"]["verdict"] == "hold"


@pytest.mark.parametrize("winner,loser,verdict", [("R4", "R5", "hold"), ("R5", "R4", "rework")])
def test_added_priority_settles_the_conflict(winner, loser, verdict):
    assert verdicts(added=[(winner, loser)])["L-4105"]["verdict"] == verdict


def test_z3_finds_the_one_contradiction_and_priority_removes_it():
    found = check.check(rules.priorities([]))
    assert [c["rules"] for c in found["conflicts"]] == [["R4", "R5"]]
    assert found["never_take_effect"] == []
    assert check.check(rules.priorities([("R4", "R5")]))["conflicts"] == []


@pytest.mark.parametrize("added", [[], [("R4", "R5")], [("R5", "R4")]])
def test_clingo_and_z3_agree_on_random_lots(added):
    order = rules.priorities(added)
    _, stands, (grade, cd, particles, queue, measured, excursion) = check.encode(order)
    rng = random.Random(7)
    for _ in range(60):
        lot = {
            "lot_id": "X",
            "grade": rng.choice(GRADES),
            "chamber": rng.choice(list(CHAMBERS)),
            "cd": rng.choice([None, 270, 280, 300, 320, 330]),
            "particles": rng.choice([0, 40, 41, 90]),
            "queue_hours": rng.choice([0, 8, 9]),
        }
        hot = rng.random() < 0.5
        text = rules.program(order) + "\n" + reason.facts([lot], [lot["chamber"]] if hot else [])
        solved = {a.arguments[0].name.upper() for a in reason.solve(text) if a.name == "stands"}
        solver = check.z3.Solver()
        solver.add(
            grade == GRADES.index(lot["grade"]),
            particles == lot["particles"],
            queue == lot["queue_hours"],
            excursion == hot,
            measured == (lot["cd"] is not None),
            cd == (lot["cd"] or 300),
        )
        assert solver.check() == check.z3.sat
        model = solver.model()
        assert solved == {r for r, f in stands.items() if check.z3.is_true(model.eval(f))}


def test_sql_uses_the_grade_hierarchy_and_is_deterministic():
    body = {"measure": "lots", "group": "grade", "lot_class": "high_reliability"}
    a = client.post("/api/query", json=body).json()
    assert a == client.post("/api/query", json=body).json()
    assert a["params"] == ["automotive", "medical"]
    assert a["rows"] == [["automotive", 3], ["medical", 2]]


def test_sql_filters_by_the_reasoned_decision():
    body = {"measure": "lots", "group": "tool", "verdict": "conflict"}
    assert client.post("/api/query", json=body).json()["rows"] == [["ETCH-2", 1]]


@pytest.mark.parametrize(
    "path,body",
    [
        ("/api/query", {"measure": "lots; DROP TABLE lots", "group": "grade"}),
        ("/api/evaluate", {"added": [["R1", "R2"]]}),
        ("/api/evaluate", {"added": [["R4", "R5"], ["R5", "R4"]]}),
        ("/api/evaluate", {"cd": {"nope": 300}}),
        ("/api/evaluate", {"cd": {"L-4104": 9000}}),
    ],
)
def test_bad_input_is_refused(path, body):
    assert client.post(path, json=body).status_code == 400


def test_pages():
    assert client.get("/health").json() == {"ok": True}
    assert "wafer lots" in client.get("/").text
