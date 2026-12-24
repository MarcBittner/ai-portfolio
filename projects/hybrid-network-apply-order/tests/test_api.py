import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from applyorder.main import app

SPLIT = "split:aws:aws_ec2_transit_gateway_route.to_azure"
BYPASS = "bypass:10.20.0.0/16|10.30.0.0/16"
ROUTE = "aws:aws_ec2_transit_gateway_route.to_azure"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def sample(client):
    return client.get("/api/sample").json()


def solve(client, sample, **more):
    return client.post("/api/solve", json={**sample, **more})


def test_first_screen(client, sample):
    d = solve(client, sample).json()
    assert d["verdict"]["kind"] == "over"
    assert (d["usual"]["worst"], d["best"]["worst"], d["with_advice"]) == (14, 7, 0)
    assert set(d["advice"]) == {SPLIT, BYPASS} and d["blind"] == []
    assert [s["phase"] for s in d["best"]["steps"]].count("window") == 3


def test_the_bypass_is_inside_the_window_from_on_to_off(client, sample):
    d = solve(client, sample, edits=[SPLIT, BYPASS]).json()
    window = [s["id"] for s in d["best"]["steps"] if s["phase"] == "window"]
    assert d["verdict"]["kind"] == "clean"
    assert window[0] == BYPASS + ":on" and window[-1] == BYPASS + ":off" and len(window) == 5


def test_recut_plan_needs_only_the_bypass(client):
    recut = client.get("/api/sample?recut=true").json()
    d = solve(client, recut).json()
    assert d["advice"] == [BYPASS] and d["with_advice"] == 0


def test_a_flow_the_plans_cut_off_stops_the_change(client, sample):
    site = sample["site"].replace("  - {name: SQL backup", "  - {name: Finance to SQL, from: 10.10.8.40, to: 10.20.2.20, port: 1433, allowed: 5}\n  - {name: SQL backup")
    d = solve(client, {**sample, "site": site}).json()
    assert d["verdict"]["kind"] == "stop" and "Finance to SQL" in d["verdict"]["line"]


def test_an_impossible_order_is_shown_and_cannot_become_a_runbook(client, sample):
    ids = [s["id"] for s in solve(client, sample).json()["best"]["steps"]]
    ids[0], ids[1] = ids[1], ids[0]
    d = solve(client, sample, order=ids).json()
    assert d["yours"]["broken"] == [{"id": ids[0], "needs": ids[1]}]
    r = client.post("/api/runbook", json={**sample, "order": ids})
    assert r.status_code == 422 and "cannot be run" in r.json()["error"]


def test_failure_in_the_window(client, sample):
    ids = [s["id"] for s in solve(client, sample).json()["best"]["steps"]]
    run = solve(client, sample, run={"done": ids[: ids.index(ROUTE)], "failed": ROUTE}).json()["run"]
    assert run["advice"] == "back" and run["slack"] < 0 and len(run["back"]["ids"]) == 3


def test_runbook_has_a_command_a_check_and_an_undo(client, sample):
    text = client.post("/api/runbook", json={**sample, "edits": [SPLIT, BYPASS]}).text
    assert "terraform -chdir=azure plan -target='azurerm_virtual_network_gateway_connection.aws'" in text
    assert "Test-NetConnection 10.20.2.20 -Port 1433" in text
    assert "az network vpn-connection show -g rg-network -n cn-aws" in text
    assert "destroy -target='aws_ec2_transit_gateway_route.to_azure_low'" in text
    assert "**No way back:**" in text and "tunnel1_address" in text


@pytest.mark.parametrize(
    "body",
    [
        b"", b"nope", b"[]", b"{}", b'{"plans": {}}', b'{"plans": {"aws": null}, "site": "x"}', b"[" * 100000,
        json.dumps({"plans": {"aws": {"resource_changes": 5, "configuration": 5}}, "site": "flows: 3"}).encode(),
        json.dumps({"plans": {"aws": {"resource_changes": [], "configuration": {}}}, "site": 7}).encode(),
        json.dumps({"plans": {"aws": {"resource_changes": [], "configuration": {}}}, "site": "a: &a [1]\nb: *a"}).encode(),
        json.dumps({"plans": {"aws": {"resource_changes": [], "configuration": {}}}, "site": "x", "run": {"done": 3}}).encode(),
    ],
)  # fmt: skip
def test_nonsense_gets_an_explanation_not_a_crash(client, body):
    r = client.post("/api/solve", content=body)
    assert r.status_code == 422 and r.json()["error"]


@pytest.mark.parametrize(
    "more",
    [{"edits": ["split:nothing"]}, {"edits": ["bypass:a|b"]}, {"edits": ["bypass:"]}, {"order": ["x"]},
     {"run": {"done": ["x"]}}, {"run": {"done": [], "failed": "x"}}, {"run": {"done": [], "failed": ROUTE}}],
)  # fmt: skip
def test_wrong_steps_and_edits_are_refused(client, sample, more):
    r = solve(client, sample, **more)
    assert r.status_code == 422 and r.json()["error"]


def test_too_large_is_refused(client):
    r = client.post("/api/solve", content=b" " * 8_000_001)
    assert r.status_code == 422 and "8 MB" in r.json()["error"]


def test_two_visitors_do_not_see_each_other(client, sample):
    jobs = [{}, {"edits": [SPLIT, BYPASS]}] * 4
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda more: solve(client, sample, **more).json()["best"]["worst"], jobs))
    assert got == [7, 0] * 4
