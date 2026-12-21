import pytest
from fastapi.testclient import TestClient

from resolver import ai, api
from resolver.evaluate import run_eval
from resolver.sports import SportsEngine, build, compare, norm_school


@pytest.fixture()
def client():
    api.sports.reset()
    api.engine.reset()
    return TestClient(api.app)


def test_same_data_every_time_and_gate_passes():
    assert build(11).records == build(11).records
    r = run_eval(SportsEngine())
    assert r["gate_failures"] == []
    assert r["modes"]["rules only"]["overall"]["fp"] == 0


def test_brothers_other_sport_and_same_name_are_never_merged_by_rule():
    e = SportsEngine()
    traps = {t for p in e.pairs.values() if p.decision == "merge" for t in [e.ds.trap_of[p.a]] if (p.a, p.b) not in e.truth}
    assert not traps
    assert {"brothers", "same name", "other sport"} <= set(e.ds.trap_of.values())


def test_school_abbreviation_is_the_same_school():
    assert norm_school("Lakeshore St.") == "Lakeshore State"


def test_position_change_goes_to_a_person():
    e = SportsEngine()
    moved = [p for p in e.pairs.values() if (p.a, p.b) in e.truth and p.feats["position"] == 0.0]
    assert moved and all(p.decision == "review" for p in moved)


def test_every_true_pair_the_rules_miss_is_in_review():
    e = SportsEngine()
    assert all(e.pairs[k].decision != "no_match" for k in e.truth if k in e.pairs)
    assert all(k in e.pairs for k in e.truth)


def test_approving_a_match_gives_the_transfer_a_destination(client):
    before = {t["id"]: t for t in client.get("/api/transfers").json()}
    q = client.get("/api/queue").json()
    x = next(x for x in q if (x["a"], x["b"]) in api.sports.truth and x["src"] == ["portal", "roster"]
             and before.get(x["a"], {}).get("state") == "review")  # fmt: skip
    client.post("/api/decide", json={"a": x["a"], "b": x["b"], "verdict": "merge"})
    after = {t["id"]: t for t in client.get("/api/transfers").json()}[x["a"]]
    assert after["state"] == "landed" and after["to"] == [api.sports.raw[x["b"]].school]


def test_sports_is_default_and_datasets_do_not_mix(client):
    assert set(client.get("/api/run").json()["sources"]) == {"portal", "roster", "juco"}
    assert set(client.get("/api/run?d=customer").json()["sources"]) == {"crm", "billing", "support"}
    q = client.get("/api/queue").json()[0]
    client.post("/api/decide", json={"a": q["a"], "b": q["b"], "verdict": "merge"})
    assert client.get("/api/audit").json() and not client.get("/api/audit?d=customer").json()
    assert client.get("/api/run?d=other").status_code == 404
    assert client.get("/customer").status_code == 200


def test_ai_merge_without_evidence_is_downgraded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    e = SportsEngine()
    p = next(p for p in e.by_decision("review") if p.feats["home_town"] is None)
    seen = {}

    def reply(prompt, system):
        seen.update(prompt=prompt, system=system)
        return '{"verdict":"merge","fields":["home_town"],"reason":"same"}', "hosted", "model"

    monkeypatch.setattr(ai, "_gateway", reply)
    assert e.propose(p.a, p.b).verdict == "unsure"
    assert "athlete" in seen["system"] and "home_town: missing" in seen["prompt"]


def test_two_destinations_are_flagged():
    e = SportsEngine()
    for p in e.by_decision("review"):
        e.decide(p.a, p.b, "merge")
    assert any(t["state"] == "conflict" and len(t["to"]) > 1 for t in e.transfers())


def test_compare_does_not_depend_on_order():
    a, b = build(11).records[:2]
    assert compare(a, b) == compare(b, a)
