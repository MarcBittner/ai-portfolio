from fastapi.testclient import TestClient

from netdesk import plan
from netdesk.api import app

client = TestClient(app)


def item(i, owner="Ana", days=4, due=1, depends=(), kind="roadmap"):
    return {"id": i, "title": i, "objective": "o", "owner": owner, "days": days, "due": due, "depends": list(depends), "kind": kind}


def rows(items, **kw):
    return {r["id"]: r for r in plan.forecast(items, **kw)["items"]}


def test_owner_queue_and_dependencies_move_the_finish_week():
    got = rows([item("A", days=5), item("B", owner="Bo", days=5, depends=["A"]), item("C", days=5)])
    assert (got["A"]["finish_week"], got["B"]["finish_week"], got["C"]["finish_week"]) == (2, 3, 3)
    assert got["B"]["status"] == "late" and "waits for A" in got["B"]["why"]
    assert "queued behind A" in got["C"]["why"]


def test_production_load_takes_capacity():
    assert rows([item("A")], load={"Ana": 0})["A"]["finish_week"] == 1
    assert rows([item("A")], load={"Ana": 3})["A"]["finish_week"] == 2


def test_no_owner_and_what_waits_on_it():
    got = rows([item("A", owner=""), item("B", depends=["A"])])
    assert got["A"]["status"] == "no owner"
    assert got["B"]["status"] == "blocked"


def test_tradeoff_names_a_deferral_that_brings_the_late_item_on_time():
    items = [item("A", days=4), item("B", days=4)]
    out = plan.forecast(items)
    t = out["tradeoffs"][0]
    assert (t["late"], t["defer"]) == ("B", "A")
    assert rows(items)["B"]["status"] == "late" and rows(items, deferred=["A"])["B"]["status"] == "tight"


def test_cycle_and_unknown_dependency_are_refused():
    for bad, word in (([item("A", depends=["B"]), item("B", depends=["A"])], "circle"), ([item("A", depends=["Z"])], "Z")):
        r = client.post("/api/plan", json={"items": bad})
        assert r.status_code == 422 and word in r.json()["detail"]


def test_sample_plan_has_risks_and_a_note():
    out = client.post("/api/plan", json={}).json()
    assert {"late", "no owner"} <= {r["status"] for r in out["items"]}
    assert out["tradeoffs"] and "Decision needed" in out["note"]


def test_own_csv_and_its_errors():
    head = "id,title,owner,days,due_week,depends,kind\n"
    ok = client.post("/api/plan", json={"csv": head + "A,Fix failover,Ana,3,1,,production\nB,Ship it,Ana,3,1,A,roadmap"})
    assert [r["status"] for r in ok.json()["items"]] == ["on time", "late"]
    for body, word in ((head + "A,x,Ana,soon,1,,roadmap", "line 2: days"), ("id,title\nA,x", "header"), (head, "no items")):
        r = client.post("/api/plan", json={"csv": body})
        assert r.status_code == 422 and word in r.json()["detail"]
