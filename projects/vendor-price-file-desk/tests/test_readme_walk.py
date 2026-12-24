"""The guided path of the README, with the figures it promises. Change one and the other must follow."""

import uuid

import pytest

from test_store import Browser

STEPS = [
    ("Use Stocking Dealer", {"cost": "Stocking Dealer"}, {"down": 82}),
    ("Use Drop Ship", {"cost": "Drop Ship"}, {"down": 0, "up": 82}),
    ("Confirm carton reading", {"cost": "Drop Ship", "carton": {"2": "carton", "6": "each"}}, {"held": 6}),
    ("Stop selling 33", {"cost": "Drop Ship", "carton": {"2": "carton", "6": "each"}, "missing": "stop"}, {"stop": 33}),
]


@pytest.mark.django_db
def test_guided_path():
    b = Browser()
    first = b.post("check", **b.october()).json()
    cost = first["questions"][0]
    assert {c["name"]: c["same"] for c in cost["columns"]} == {"Stocking Dealer": 0, "Drop Ship": 22, "MSRP": 0}
    before = b.prices()
    for button, answers, promised in STEPS:
        d = b.post("check", **b.october(answers=answers)).json()
        assert {k: d["summary"][k] for k in promised} == promised, button
    typed = {"HAL-3505": "589.84"}  # the file says 58.98
    d = b.post("check", **b.october(answers=answers, typed=typed)).json()
    assert d["summary"]["held"] == 5
    done = b.load(answers=answers, typed=typed).json()
    november = {"vendor": "fennwick", "file_id": "rugs-november"}
    after = b.post("check", **november).json()
    assert after["ready"] and not any(q["open"] for q in after["questions"])
    assert b.post("undo", vendor="fennwick", load=done["id"]).status_code == 200
    assert b.prices() == before
    assert b.load(key=str(uuid.uuid4()), version=1).status_code == 409


@pytest.mark.django_db
def test_repaired_skus_named_in_the_readme():
    b = Browser()
    rows = {r["sku"]: r["file_sku"] for r in b.post("check", **b.october()).json()["rows"]}
    assert (rows["0043427"], rows["20E03"]) == ("43427", "2.00E+04")
