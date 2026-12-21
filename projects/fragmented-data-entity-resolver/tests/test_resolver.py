import json
import re

import pytest
from fastapi.testclient import TestClient

from resolver import ai, api
from resolver.data import build, true_pairs
from resolver.engine import Engine
from resolver.evaluate import run_eval
from resolver.rules import REVIEW
from resolver.tokens import dice, norm_email, norm_phone, tokenize


@pytest.fixture()
def client():
    api.engine.reset()
    api.sports.reset()
    c = TestClient(api.app)
    c.params = {"d": "customer"}
    return c


def test_dataset_deterministic_with_traps():
    a, b = build(7), build(7)
    assert [r.__dict__ for r in a.records] == [r.__dict__ for r in b.records]
    assert {"household", "twin", "namesake"} <= set(a.trap_of.values())
    assert len(true_pairs(a)) == 124


def test_normalisation():
    assert norm_email("J.Smith+help@Gmail.com") == "jsmith@gmail.com"
    assert norm_phone("(503) 555-0142") == norm_phone("+15035550142")


def test_bloom_dice_tolerates_typo_not_other_name():
    r = build(7).records[0]
    t = tokenize(r)
    typo = type(r)(**{**r.__dict__, "last": r.last[:2] + r.last[3] + r.last[2] + r.last[4:]})
    other = type(r)(**{**r.__dict__, "last": "Zzyzx"})
    assert dice(t.last, tokenize(typo).last) > 0.6 > dice(t.last, tokenize(other).last)


def test_linker_never_receives_raw_fields():
    e = Engine()
    blob = json.dumps([e.queue(), e.entities()]).lower()
    for r in e.ds.records:
        for v in (r.email, norm_phone(r.phone), r.dob):
            if v:
                assert v.lower() not in blob
    assert not any(isinstance(v, str) and "@" in v and "***" not in v
                   for t in e.toks.values() for v in t.mask.values())


def test_vetoes_keep_traps_apart():
    e = Engine()
    merged = {(p.a, p.b) for p in e.pairs.values() if p.decision == "merge"}
    assert not any(e.ds.entity_of[a] != e.ds.entity_of[b] for a, b in merged)


def test_eval_reproduces_exactly_and_gate_passes():
    r1, r2 = run_eval(Engine()), run_eval(Engine())
    assert r1 == r2
    assert r1["gate_failures"] == []
    assert r1["modes"]["rules only"]["overall"]["precision"] == 1.0
    assert (r1["modes"]["rules + proposer + reviewer"]["overall"]["recall"]
            > r1["modes"]["rules only"]["overall"]["recall"])


def test_gate_trips_when_floor_raised(monkeypatch):
    import resolver.evaluate as ev
    monkeypatch.setattr(ev, "GATE", {"modes": {"rules only": {"recall": 1.01}}, "proposer_accuracy": 0})
    assert run_eval(Engine())["gate_failures"]


def test_validate_rejects_uncited_merge():
    e = Engine()
    p = e.by_decision(REVIEW)[0]
    bad = ai.validate({"verdict": "merge", "fields": [], "reason": "x"}, p)
    assert bad[0].verdict == "unsure" and bad[1]
    assert ai.validate({"verdict": "maybe"}, p) is None
    assert ai.validate({"verdict": "no_merge", "fields": [], "reason": "x"}, p)[1] == ""


def test_card_has_no_raw_values():
    e = Engine()
    p = e.by_decision(REVIEW)[0]
    c = ai.card(p, e.toks[p.a], e.toks[p.b])
    for i in (p.a, p.b):
        r = e.raw[i]
        assert all(v not in c for v in (r.email, r.dob, r.last) if v)


def test_gateway_offline_tier_falls_back_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(ai, "_gateway", lambda prompt: ("canned", "offline", "x"))
    e = Engine()
    p = e.by_decision(REVIEW)[0]
    prop = ai.propose(p, e.toks[p.a], e.toks[p.b])
    assert "offline" in prop.label and prop.verdict in ai.VERDICTS


def test_gateway_live_answer_is_validated(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    e = Engine()
    p = e.by_decision(REVIEW)[0]
    monkeypatch.setattr(ai, "_gateway", lambda prompt: (
        '{"verdict":"merge","fields":["email"],"reason":"same"}', "fallback", "Qwen2.5-3B"))
    prop = ai.propose(p, e.toks[p.a], e.toks[p.b])
    assert prop.verdict == "unsure" and "Qwen" in prop.label


def test_api_flow_audit_and_persistence(client):
    assert client.get("/health").json()["status"] == "ok"
    q = client.get("/api/queue").json()
    assert q and all(x["decision"] is None for x in q)
    a, b = q[0]["a"], q[0]["b"]
    n_before = client.get("/api/run").json()["entities"]
    pr = client.post("/api/propose", json={"a": a, "b": b}).json()
    assert pr["proposal_live"] and pr["proposal"]["verdict"] in ai.VERDICTS
    d = client.post("/api/decide", json={"a": a, "b": b, "verdict": "merge"}).json()
    assert d["decision"] == "merge"
    log = client.get("/api/audit").json()
    assert log[-1]["pair"] == [a, b] and log[-1]["verdict"] == "merge"
    assert client.get("/api/run").json()["entities"] == n_before - 1
    assert client.get("/api/eval").json()["live_proposals"]["asked"] == 1


def test_api_rejects_non_grey_pairs_and_bad_verdicts(client):
    e = api.engine
    clear = next(p for p in e.pairs.values() if p.decision == "merge")
    assert client.post("/api/propose", json={"a": clear.a, "b": clear.b}).status_code == 404
    q = client.get("/api/queue").json()[0]
    r = client.post("/api/decide", json={"a": q["a"], "b": q["b"], "verdict": "bogus"})
    assert r.status_code == 422


def test_entities_have_provenance(client):
    es = client.get("/api/entities").json()
    multi = [x for x in es if x["size"] > 1]
    assert multi
    for x in multi:
        assert x["links"] and all(v["from"] in x["records"] for v in x["golden"].values())
        assert re.fullmatch(r"ENT-\w+-\d+", x["id"])


def test_security_headers_and_index(client):
    r = client.get("/")
    assert r.status_code == 200 and "Fragmented-data entity resolver" in r.text
    assert r.headers["x-frame-options"] == "DENY"
