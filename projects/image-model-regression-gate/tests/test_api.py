import pytest
from fastapi.testclient import TestClient

from seedgate.main import app

client = TestClient(app)


def rows(reply):
    assert reply.status_code == 200, reply.text
    return {r["cell"]: r for r in reply.json()["rows"]}


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Can this pull request merge?" in client.get("/").text


def test_the_guided_path_ends_in_a_merge(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    first = client.post("/api/run", json={}).json()
    assert first["overall"] == "block"
    seeds = {}
    while open_rows := [r for r in first["rows"] if r["next"]]:
        seeds |= {r["cell"]: r["next"] for r in open_rows}
        first = client.post("/api/run", json={"seeds": seeds}).json()
    blocked = {r["cell"] for r in first["rows"] if r["state"] == "block"}
    assert blocked == {"base:T4", "turbo:H100", "turbo:A100", "turbo:L4", "turbo:T4"}
    assert sum(r["runner_ms"] for r in first["rows"]) < first["fixed_ms"] / 2

    cause = client.post("/api/cause", json={}).json()
    assert {p["cell"]: set(p["drop"]) for p in cause["pairs"]} == {
        "base:T4": {"decode"},
        "turbo:H100": {"cache"},
        "turbo:A100": {"cache"},
        "turbo:L4": {"cache"},
        "turbo:T4": {"cache", "decode"},
    }
    assert [p["id"] for p in cause["plans"]] == ["exceptions", "everywhere"]
    for plan in cause["plans"]:
        done = client.post("/api/confirm", json={"holds": plan["holds"]}).json()
        assert done["overall"] == "pass"
        assert ("exceptions:" in done["rollout"]) == (plan["id"] == "exceptions")


def test_dearer_upkeep_turns_the_advice():
    cause = client.post("/api/cause", json={"upkeep": 1000}).json()
    assert cause["plans"][0]["id"] == "everywhere"


def test_a_plan_that_holds_nothing_back_is_refused():
    done = client.post("/api/confirm", json={"holds": {}}).json()
    assert done["overall"] == "block" and done["rollout"] is None


def test_two_visitors_do_not_touch_each_other():
    mine = {"change": {"attention": True, "cache": 0, "decode": False}}
    before = rows(client.post("/api/run", json=mine))
    client.post("/api/run", json={"change": {"cache": 2}, "allowed_loss": 1})
    assert rows(client.post("/api/run", json=mine)) == before


def test_nothing_switched_on():
    off = {"change": {"attention": False, "cache": 0, "decode": False}}
    assert client.post("/api/run", json=off).json()["overall"] == "pass"
    cause = client.post("/api/cause", json=off)
    assert cause.status_code == 200 and cause.json()["pairs"] == []


@pytest.mark.parametrize(
    "path, body",
    [
        ("run", {"change": {"cache": 1}}),
        ("run", {"change": {"cache": 99}}),
        ("run", {"seeds": {"base:H100": 1_000_000}}),
        ("run", {"seeds": {"nope": 8}}),
        ("run", {"allowed_loss": "x"}),
        ("pictures", {"cell": "../etc"}),
        ("pictures", {"cell": "base:T4", "first_seed": -8}),
        ("confirm", {"holds": {"base:T4": ["everything"]}}),
        ("judge", {"csv": "hello"}),
    ],
)
def test_wrong_input_gets_a_sentence_back(path, body):
    reply = client.post(f"/api/{path}", json=body)
    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], str)


def test_dead_model_still_gives_the_cause(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    cause = client.post("/api/cause", json={}).json()
    assert cause["suspects_by"] == "a rule: the language model did not give a usable answer"
    assert len(cause["pairs"]) == 5


def test_a_plan_that_is_not_confirmed_can_still_ship_without_the_open_pair():
    # A cache on every 3rd step leaves one pair too close to call on new seeds.
    gate = {"change": {"attention": True, "cache": 3, "decode": True}}
    plan = client.post("/api/cause", json=gate).json()["plans"][0]
    done = client.post("/api/confirm", json=gate | {"holds": plan["holds"]}).json()
    left = [r["cell"] for r in done["rows"] if r["state"] != "pass"]
    assert left and done["rollout"] is None
    holds = plan["holds"] | {c: ["attention", "cache", "decode"] for c in left}
    again = client.post("/api/confirm", json=gate | {"holds": holds}).json()
    assert again["overall"] == "pass"
    assert "{endpoint: base, gpu: T4, attention: full, cache: off, decode: full}" in again["rollout"]


def test_a_wrong_address_leads_back_to_the_page():
    reply = client.get("/nope")
    assert reply.status_code == 404
    assert 'href="/"' in reply.text


def test_api_answers_are_not_cached():
    assert client.get("/api/setup").headers["cache-control"] == "private, no-store"
