import pytest
from fastapi.testclient import TestClient

from mmparity.api import app
from mmparity.compare import run
from mmparity.jobs import Fixes

client = TestClient(app)


@pytest.mark.parametrize("partitions", [8, 32])
def test_unrepaired_job_differs_and_each_cause_is_named(partitions):
    r = run(partitions, Fixes())
    assert r["verdict"] == "differs"
    assert {c["id"] for c in r["causes"]} == {"order", "money", "spans", "blank"}


@pytest.mark.parametrize("partitions", [8, 32])
@pytest.mark.parametrize("left_out", ["order", "money", "spans"])
def test_no_repair_is_optional(partitions, left_out):
    fixes = Fixes(**{n: n != left_out for n in ("order", "money", "spans", "blank")})
    assert run(partitions, fixes)["verdict"] == "differs"


@pytest.mark.parametrize("partitions", [2, 8, 32])
def test_all_repairs_give_the_same_answer(partitions):
    assert run(partitions, Fixes(True, True, True, True))["verdict"] == "same"
    accepted = run(partitions, Fixes(True, True, True), accept_blank=True)
    assert accepted["verdict"] == "same_except_accepted" and accepted["accepted"] == 12


def test_a_two_partition_trial_run_hides_the_tie():
    assert "order" not in {c["id"] for c in run(2, Fixes())["causes"]}


def test_accepting_blank_rows_accepts_nothing_else():
    r = run(8, Fixes(), accept_blank=True)
    assert r["verdict"] == "differs" and all(not c["accepted"] for c in r["cells"] if c["plan"])


def test_detail_shows_the_rows_behind_a_cell():
    cell = next(c for c in run(8, Fixes())["cells"] if "member_months" in c["changed"] and c["plan"])
    d = client.get("/api/detail", params={"month": cell["month"], "plan": cell["plan"]}).json()
    assert d["counted_twice"] > 0


def test_own_files():
    old = "month,plan,paid\n2025-01,A,10.50\n2025-02,A,7\n"
    new = "month,plan,paid\n2025-01,A,10.5\n2025-03,A,7\n"
    r = client.post("/api/compare", json={"old": old, "new": new, "keys": 2}).json()
    assert r["totals"] == {"changed": 0, "missing": 1, "extra": 1} and not r["same"]
    changed = client.post("/api/compare", json={"old": old, "new": old.replace("10.50", "10.51")}).json()
    assert changed["changed"] == [{"key": ["2025-01", "A"], "column": "paid", "old": "10.50", "new": "10.51"}]


@pytest.mark.parametrize("body,field", [
    ({"old": "", "new": "a,b\n1,2", "keys": 1}, "old"),
    ({"old": "a,b\n1,2", "new": "a,c\n1,2", "keys": 1}, "new"),
    ({"old": "a,b\n1,2\n1,3", "new": "a,b\n1,2", "keys": 1}, "old"),
    ({"old": "a,b\n1,2", "new": "a,b\n1,2", "keys": 9}, "keys"),
])
def test_bad_input_names_the_field(body, field):
    r = client.post("/api/compare", json=body)
    assert r.status_code == 422 and r.json()["error"]["field"] == field


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "made up" in client.get("/").text
