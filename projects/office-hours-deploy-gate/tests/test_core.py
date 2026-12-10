import pytest
from fastapi.testclient import TestClient

from deploygate_hours import api, llm
from deploygate_hours.data import CHANGES, SERVICES
from deploygate_hours.engine import Session, ShipError, exposed, gate, offices, review, rollout


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.sessions.clear()
    return TestClient(api.app)


def _gate(cid):
    c = CHANGES[cid]
    return gate(c["facts"], SERVICES[c["service"]]["replicas"])


@pytest.mark.parametrize("cid,expected", [("D-101", "self_serve"), ("D-102", "blocked"), ("D-103", "self_serve"), ("D-104", "blocked"), ("D-105", "self_serve"), ("D-106", "blocked"),
                                          ("D-107", "self_serve")])
def test_gate(cid, expected):
    assert _gate(cid) == expected


@pytest.mark.parametrize("cid,outcome,last_step", [("D-101", "shipped", 100), ("D-103", "rolled_back", 5), ("D-105", "rolled_back", 25), ("D-107", "paused", 25)])
def test_rollout(cid, outcome, last_step):
    r = rollout(CHANGES[cid], 10)
    assert (r["outcome"], r["steps"][-1]["traffic"]) == (outcome, last_step)


@pytest.mark.parametrize("cid", ["D-102", "D-104"])
def test_suggested_fix_clears_every_check(cid):
    s = Session()
    with pytest.raises(ShipError):
        s.ship(cid, 10)
    s.fix(cid)
    s.ship(cid, 10)
    assert s.results[cid]["outcome"] == "shipped"


def test_closed_offices_get_the_new_version_first():
    assert offices(20)["open"] == 0
    assert exposed(25, 5)["open_practices"] == 0
    assert exposed(25, 10)["open_practices"] > 0
    assert exposed(100, 10)["open_practices"] == offices(10)["open"]


def test_review_of_pasted_config():
    failed = {c["id"] for c in review("ALTER TABLE a DROP COLUMN b;\nCREATE INDEX i ON a (c);", "spring.datasource.password=hunter2\nspring.datasource.hikari.maximum-pool-size=50", 6) if not c["ok"]}
    assert failed == {"migration", "index", "shutdown", "probes", "pool", "secrets"}


def test_commented_out_sql_is_ignored():
    assert all(c["ok"] for c in review("-- ALTER TABLE a DROP COLUMN b;\nCREATE INDEX CONCURRENTLY i ON a (c);", "", 6))


def test_agent_cannot_approve_new_access():
    s = Session()
    s.fix("D-106")
    with pytest.raises(ShipError):
        s.ship("D-106", 10)
    with pytest.raises(ShipError) as exc:
        s.approve("D-106", "release-agent")
    assert exc.value.status == 403
    s.approve("D-106", "Sam")
    s.ship("D-106", 10)
    assert s.snapshot()["tally"] == {"released": 1, "without_a_person": 0, "rolled_back": 0}


def test_model_reply_must_be_backed_by_logs():
    s = Session()
    s.ship("D-103", 10)
    view = s.view("D-103")
    assert llm.grounded("A LazyInitializationException: the InsurancePlan proxy is read with no Session.", view)
    assert not llm.grounded("The network cable was unplugged.", view)
    assert not llm.grounded("LazyInitializationException hit 9999 appointments.", view)


def test_api_walk(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "dental chairs" in client.get("/").text
    assert client.get("/api/offices").json()["20"]["open"] == 0
    body = {"session": "t", "change": "D-103", "hour": 5}
    shipped = client.post("/api/ship", json=body).json()["change"]["rollout"]
    assert (shipped["outcome"], shipped["steps"][-1]["open_practices"]) == ("rolled_back", 0)
    assert client.post("/api/explain", json=body).json()["label"].startswith("rule-written")
    assert client.post("/api/ship", json=body).status_code == 409
    assert client.post("/api/review", json={"sql": "", "properties": "", "replicas": 6}).status_code == 200
    assert client.get("/api/change", params={"session": "t", "change": "nope"}).status_code == 404
