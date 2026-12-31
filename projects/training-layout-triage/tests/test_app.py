import pytest
from fastapi.testclient import TestClient

from layouttriage import layout, samples
from layouttriage.main import app
from layouttriage.triage import triage

client = TestClient(app)
JOB = {"params_b": 70, "layers": 64, "hidden": 8192, "tokens": 32768, "batch": 1, "expert_share": 0, "experts": 0,
       "gpus": 1024, "per_node": 8, "gpu_gib": 80}


def test_memory_of_one_layout_by_hand():
    r = layout.memory(layout.Job(**JOB), tp=1, pp=1, ep=1, fsdp=False)
    assert r["parts"]["state"] == round(70e9 * 12 / 2**30, 2)
    assert not r["fits"]


def test_preferred_layout_fits_and_has_the_fewest_cuts():
    rows = layout.layouts(layout.Job(**JOB))
    best = rows[0]
    assert best["fits"] and best["need_gib"] <= 80
    fitting = [r for r in rows if r["fits"]]
    assert best["pp"] == min(r["pp"] for r in fitting)
    assert all(r["tp"] <= 8 and r["tp"] * r["pp"] * r["dp"] == 1024 for r in rows)


def test_when_nothing_fits_the_smallest_need_comes_first():
    rows = layout.layouts(layout.Job(**JOB | {"tokens": 8_000_000}))
    assert not rows[0]["fits"] and rows[0]["need_gib"] == min(r["need_gib"] for r in rows)


def test_expert_parallel_divides_only_the_experts():
    job = layout.Job(**JOB | {"expert_share": 0.5, "experts": 8})
    one, eight = (layout.memory(job, 1, 1, e, False)["parts"]["state"] for e in (1, 8))
    assert eight == pytest.approx(one * (0.5 + 0.5 / 8), rel=1e-3)


@pytest.mark.parametrize("key,culprits,verdict", [
    ("gpu", [19], "A node with a fault never arrived"),
    ("loader", [6], "A rank never arrived and its node reports no fault"),
    ("network", [], "Every rank arrived, the call did not finish"),
])
def test_sample_logs_name_the_rank(key, culprits, verdict):
    s = samples.build()[key]
    r = client.post("/api/triage", json={"log": s["log"], "world": s["world"]}).json()
    assert (r["culprits"], r["verdict"]) == (culprits, verdict)


def test_a_rank_that_wrote_nothing_is_named():
    log = "rank=0 node=a seq=1 op=AllReduce group=w state=enter\nrank=2 node=a seq=1 op=AllReduce group=w state=enter"
    assert triage(log, world=3)["culprits"] == [1]


def test_finished_run_has_no_culprit():
    log = "rank=0 node=a seq=1 op=B group=w state=enter\nrank=0 node=a seq=1 op=B group=w state=done"
    assert triage(log)["verdict"] == "No rank is waiting"


@pytest.mark.parametrize("path,body", [
    ("/api/triage", {"log": "hello"}),
    ("/api/triage", {"log": "rank=99999999 node=a seq=1 op=B group=w state=enter"}),
    ("/api/layouts", JOB | {"gpus": 1001}),
    ("/api/layouts", JOB | {"expert_share": 0.5}),
    ("/api/layouts", JOB | {"params_b": None}),
])
def test_wrong_input_is_refused(path, body):
    assert client.post(path, json=body).status_code == 422


def test_page():
    assert "made up" in client.get("/").text
