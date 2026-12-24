import json

import httpx
import pytest
from fastapi.testclient import TestClient

from routeplan import catalog, main, probe
from routeplan.contract import Recording, check
from routeplan.desk import State, desk, world_of
from routeplan.plan import solve
from routeplan.simulate import World, run


@pytest.fixture
def client(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(main, "cap", probe.DayCap(100))
    return TestClient(main.app)


def fixed():
    return {"recordings": catalog.recordings()["after_fix"]}


def test_the_story_of_the_sample():
    before, after = desk(State()), desk(State(**fixed()))
    assert before["today"]["worst"] == "Halden" and before["today"]["worst_lost"] > 30
    assert before["today"]["normal"]["unserved"] == 0
    assert 0 < before["plan"]["worst_lost"] < 5
    assert after["plan"]["worst_lost"] == 0
    assert after["plan"]["normal"]["cost_day"] < before["plan"]["normal"]["cost_day"] < before["today"]["normal"]["cost_day"]
    assert before["cheapest_day"] < before["plan"]["normal"]["cost_day"]


def test_the_cheapest_table_is_the_cheapest():
    # What the page calls the cheapest table carries no charge for moving a route.
    state = State(**fixed())
    w, _ = world_of(state)
    assert desk(state)["cheapest_day"] == pytest.approx(run(w, solve(w, 0, 5, stay=0))["cost_day"], abs=0.1)


def test_the_plan_is_run_through_the_same_simulation_and_breaks_no_rule():
    for state in (State(), State(**fixed()), State(survive=60), State(spare=20)):
        got = desk(state)
        for r in [got["plan"]["normal"], *got["plan"]["losses"].values()]:
            assert r["refusing"] == [] and r["broken"] == 0


def test_each_step_of_the_order_is_no_worse_than_today(client):
    today = desk(State())["today"]
    steps = client.post("/api/order", json={}).json()
    assert len(steps) == len({s["route"] for s in steps}) and steps[-1]["worst"] < 5
    assert all(s["worst"] <= today["worst_lost"] and s["now"] <= today["normal"]["broken"] for s in steps)


def test_accepting_a_larger_loss_is_cheaper():
    costs = [desk(State(survive=s))["plan"]["normal"]["cost_day"] for s in (100, 90, 0)]
    assert costs[0] > costs[1] >= costs[2]


def test_random_tables_keep_every_limit():
    import random
    rng = random.Random(3)
    base = catalog.sample()
    seen = {p: check(Recording(**r)) for p, r in catalog.recordings()["recorded"].items()}
    for _ in range(40):
        c = base.model_copy(deep=True)
        for p in c.providers:
            p.limit_ktpm = rng.randrange(2000, 40000)
        for r in c.routes:
            r.peak_ktpm = rng.randrange(500, 9000)
        w = World(c, seen)
        table = solve(w, rng.choice([0, 80, 100]), 5)
        for down in [None, *(p.id for p in c.providers)]:
            got = run(w, table, down)
            assert got["refusing"] == [] and got["broken"] == 0
            assert all(got["load"][t] <= c.limit(t) for t in got["load"])


def test_own_catalogue(client):
    own = client.get("/api/sample").json()
    own["providers"][0]["limit_ktpm"] = 60000
    got = client.post("/api/desk", json={"catalog": json.dumps(own)}).json()
    assert not got["sample"] and got["providers"][0]["contract"] is None and got["targets"][1]["limit"] == 60000


def edit(change):
    own = catalog.sample().model_dump()
    change(own)
    return json.dumps(own)


@pytest.mark.parametrize("text, says", [
    ("", "JSON"), ("{", "JSON"), ("[]", "object"), ("{}", "providers"),
    (edit(lambda c: c["routes"][0]["weights"].update(Halden=10)), "add up to 100"),
    (edit(lambda c: c["routes"][0].update(fallbacks=["Nobody"])), "Nobody"),
    (edit(lambda c: c["providers"].append(c["providers"][0])), "twice"),
    (edit(lambda c: c["routes"][2].update(peak_ktpm=-1)), "routes › 3 › peak_ktpm"),
    (edit(lambda c: c["offers"][0].update(input="a lot")), "offers › 1 › input"),
])
def test_a_wrong_catalogue_is_refused_in_words(client, text, says):
    reply = client.post("/api/desk", json={"catalog": text})
    assert reply.status_code == 422 and says in reply.json()["detail"]


def test_two_visitors_do_not_meet(client):
    client.post("/api/desk", json=fixed())
    reply = client.post("/api/desk", json={})
    assert not next(p for p in reply.json()["providers"] if p["id"] == "Corvid")["contract"]["tools"]
    assert reply.headers["cache-control"] == "private, no-store"


def test_the_probe_says_when_no_model_is_there(client, monkeypatch):
    got = client.post("/api/probe").json()
    assert not got["live"] and "No model is connected" in got["why"] and not got["result"]["tools"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in client.post("/api/probe").json()["why"]


def test_the_probe_reads_a_live_stream(client, monkeypatch):
    asked = []

    def handler(request):
        asked.append(json.loads(request.content))
        return httpx.Response(200, text=catalog.recordings()["recorded"]["Halden"]["stream"])

    real = httpx.AsyncClient
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1")
    monkeypatch.setattr(probe.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    got = client.post("/api/probe").json()
    assert got["live"] and got["result"]["tools"] and asked[0]["stream"] is True and asked[0]["tools"]
    # Nobody counted the tokens that were sent, so the answer may not claim that they match the bill.
    assert [f["name"] for f in got["result"]["findings"]] == ["Stream", "Request ID", "Tool call"]
