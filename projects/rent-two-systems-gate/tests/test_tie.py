import json
import re

import pytest
from fastapi.testclient import TestClient

from app import data, main
from app.tie import FIXES, classify, tie


def by_suite(result):
    return {r["suite"]: r for r in result["rows"]}


def test_first_visit_is_closed_and_every_cent_has_a_reason():
    r = tie()
    assert r["leases"] == 24 and r["agreeing"] == 20
    assert {s: x["kind"] for s, x in by_suite(r).items() if x["diff"]} == {
        "210": "wrong_account", "330": "free_month", "420": "part_month", "510": "billed_after_end"}
    assert r["roll"] - r["books"] == r["allowed"] + r["open_net"]
    assert r["unexplained"] == 0 and not r["may_report"]


def test_each_correction_shrinks_what_is_left_and_the_gate_opens_at_zero():
    left = [tie(f)["open_gross"] for f in ((), ("210",), ("210", "510"))]
    assert left == [1320000, 590000, 0]
    assert not tie(["510"])["may_report"]
    done = tie(FIXES)
    assert done["may_report"] and done["next_fix"] is None
    assert done["difference"] == done["allowed"] == 1280000 + 379839


def test_a_difference_no_rule_covers_keeps_the_gate_closed():
    lease = dict(data.LEASES[0])
    kind, *_ = classify(lease, lease["rent"], [])
    assert kind == "unexplained"


def test_unknown_or_repeated_choices_change_nothing():
    assert tie(["999"]) == tie()
    assert tie(["210", "210"]) == tie(["210"])


def test_taking_the_model_text_away_leaves_every_number(monkeypatch, tmp_path):
    client = TestClient(main.app)
    query = "/api/tie?fix=210"
    with_notes = client.get(query).json()
    monkeypatch.setattr(main, "NOTES_FILE", tmp_path / "gone.json")
    without = client.get(query).json()
    assert without.pop("notes") == {} and with_notes.pop("notes")
    assert with_notes == without


def test_the_recorded_notes_cover_the_differing_leases_and_carry_no_money():
    notes = json.loads(main.NOTES_FILE.read_text())
    assert set(notes) == {r["suite"] for r in tie()["rows"] if r["diff"]}
    assert not [n for n in notes.values() if re.search(r"\$|\d{1,3},\d{3}|\d+\.\d\d", n)]


def test_one_visitor_does_not_change_the_next():
    client = TestClient(main.app)
    client.get("/api/tie?fix=210&fix=510")
    assert client.get("/api/tie").json()["may_report"] is False


@pytest.mark.parametrize("path", ["/", "/health"])
def test_pages_answer(path):
    assert TestClient(main.app).get(path).status_code == 200
