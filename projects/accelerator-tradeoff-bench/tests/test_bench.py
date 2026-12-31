from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from bench import model, sim
from bench.main import app

client = TestClient(app)
NET, CHIP = model.NETS["moe700"], model.CHIPS["bandwidth"]
LOAD = model.Load()
DESIGNS = {"a": {"chips": 16, "chip": vars(CHIP)}, "b": {"chips": 8, "chip": vars(model.CHIPS["capacity"])}}


def test_one_chip_step_matches_hand_arithmetic():
    net = model.Net("t", 1e9, 1e9, 10, 1000, 100, False)
    chip = model.Chip(100, 1000, 100, 100, 1, 100, 1000)
    got = model.step(net, chip, 1, model.Load(weight_bytes=1), batch=10, context=1000)
    assert got["compute"] == pytest.approx(10 * (2e9 + 4 * 1000 * 100 * 10) / 100e12)
    assert got["memory"] == pytest.approx((1e9 + 10 * 1000 * 2000) / 1000e9)
    assert got["network"] == 0 and got["total"] == max(got["compute"], got["memory"])


def test_more_of_the_limiting_resource_is_faster_and_the_other_is_not():
    long = replace(LOAD, context=200_000)
    base = model.estimate(NET, CHIP, 16, long)
    assert base["bottleneck"] == "memory"
    assert model.estimate(NET, replace(CHIP, mem_gbs=CHIP.mem_gbs * 2), 16, long)["tokens_s"] > base["tokens_s"] * 1.3
    assert model.estimate(NET, replace(CHIP, tflops=CHIP.tflops * 2), 16, long)["tokens_s"] == pytest.approx(
        base["tokens_s"])


def test_a_model_that_does_not_fit_says_how_many_chips():
    r = model.estimate(model.NETS["moe16t"], CHIP, 8, LOAD)
    assert not r["fits"] and r["min_chips"] > 8
    assert model.estimate(model.NETS["moe16t"], CHIP, r["min_chips"], LOAD)["fits"]


def test_capacity_pays_only_when_the_batch_is_short_of_room():
    tight = model.spend(NET, CHIP, 16, replace(LOAD, context=400_000))
    roomy = model.spend(NET, CHIP, 16, replace(LOAD, context=1_000))
    gain = lambda rows: next(r["gain_pct"] for r in rows if r["knob"].startswith("Memory capacity"))
    assert gain(tight) > 0.5 and gain(roomy) == pytest.approx(0)


def test_drafting_helps_only_as_far_as_drafts_are_accepted():
    speed = lambda **kw: model.estimate(NET, CHIP, 16, replace(LOAD, context=200_000, **kw))["tokens_s"]
    assert speed(draft=4, accept=0.8) > speed() > speed(draft=4, accept=0.0)


def test_continuous_batching_shortens_the_wait_and_every_request_finishes():
    both = [sim.run(NET, CHIP, 16, LOAD, 4.0, continuous=c) for c in (True, False)]
    assert both[0]["p95_first_s"] < both[1]["p95_first_s"]
    assert all(r["requests"] == 200 and r["mean_batch"] <= r["batch_limit"] for r in both)
    assert sim.run(NET, CHIP, 16, LOAD, 4.0) == both[0]


def test_the_page_gets_all_its_parts():
    d = client.post("/api/estimate", json=DESIGNS).json()
    assert d["a"]["fits"] and len(d["spend"]) == 5 and len(d["techniques"]) == 6 and len(d["workloads"]) == 4
    assert client.post("/api/traffic", json=DESIGNS).json()["continuous"]["requests"] == 200


@pytest.mark.parametrize("patch,field", [({"batch": 0}, "batch"), ({"context": "big"}, "context"), ({"x": 1}, "x"),
                                         ({"a": {"chips": 2000, "chip": vars(CHIP)}}, "a.chips")])
def test_wrong_input_names_the_field(patch, field):
    r = client.post("/api/estimate", json=DESIGNS | patch)
    assert r.status_code == 422 and r.json()["detail"].startswith(field + ":")


def test_traffic_on_a_system_too_small_says_so():
    r = client.post("/api/traffic", json=DESIGNS | {"net": "moe16t"})
    assert r.status_code == 422 and "do not fit" in r.json()["detail"]
