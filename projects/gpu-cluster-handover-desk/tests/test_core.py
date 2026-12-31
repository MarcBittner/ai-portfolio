from fastapi.testclient import TestClient

from handover import core
from handover.api import app

c = TestClient(app)


def run(results=None, **kw):
    r = c.post("/api/check", json={"results": results or core.sample(), "jobs": core.SAMPLE_JOBS, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_names_the_switch_the_node_and_the_storage_fault():
    d = run()
    assert d["verdict"] == "ACCEPT IN PART"
    assert d["bad_leaves"] == ["C"]
    assert {n["name"] for n in d["nodes"] if n["held"]} == {"b3", "d2"}
    assert d["unexplained"] == [] and "switch C" in d["message"]


def test_jobs_never_use_a_held_node_or_a_slow_path_and_start_all_or_nothing():
    d = run()
    slow = {frozenset((x["a"], x["b"])) for x in d["links"] if x["slow"]}
    jobs = {j["job"]: j for j in d["jobs"]}
    for j in jobs.values():
        assert not {"b3", "d2"} & set(j["nodes"])
        assert len(j["nodes"]) in (0, j["need"])
        assert not any(frozenset((a, b)) in slow for a in j["nodes"] for b in j["nodes"])
    assert jobs["pretrain-sweep"]["nodes"] == []
    assert {j["job"]: len(j["nodes"]) for j in run(core.sample(repaired=True))["jobs"]}["pretrain-sweep"] == 12


def test_clean_delivery_is_accepted_and_costs_nothing():
    text = "node a leaf=A read=45\nnode b leaf=A read=45\nlink a b 370\n"
    d = run(text)
    assert d["verdict"] == "ACCEPT" and d["credit"]["amount"] == 0


def test_unmeasured_pair_is_not_accepted():
    d = run("node a leaf=A read=45\nnode b leaf=A read=45\nnode c leaf=A read=45\nlink a b 370\nlink a c 370\n")
    assert d["missing"] == 1 and d["verdict"] != "ACCEPT"


def test_wrong_input_names_the_line():
    for text, says in [
        ("node a leaf=A read=x\nnode b leaf=A read=1\n", "line 1: read"),
        ("node a leaf=A read=1\nlink a z 5\n", "line 2: node z"),
        ("hello", "line 1"),
    ]:
        r = c.post("/api/check", json={"results": text})
        assert r.status_code == 422 and says in r.json()["detail"]
    r = c.post("/api/check", json={"results": core.sample(), "jobs": "x many 1"})
    assert r.status_code == 422 and "jobs line 1" in r.json()["detail"]
