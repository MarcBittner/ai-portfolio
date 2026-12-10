import json

import pytest
from fastapi.testclient import TestClient

from benefits import evaluate, extract, llm, model
from benefits.api import app
from benefits.data import BY_ID, CASES

client = TestClient(app)


def by_name(fields):
    return {f["name"]: f for f in fields}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_route_and_no_wrong_confident_value(case):
    fields = extract.read_v2(case)
    assert extract.decide(fields, case)["route"] == case["expect"]
    for f in fields:
        if f["confidence"] >= extract.THRESHOLD:
            assert f["value"] == case["truth"][f["name"]], f


def test_disagreement_is_unknown_not_a_guess():
    copay = by_name(extract.read_v2(BY_ID["stale-card"]))["copay"]
    assert copay["value"] is None and "disagree" in copay["reason"]


def test_second_plan_is_found():
    d = extract.decide(extract.read_v2(BY_ID["hidden-coverage"]), BY_ID["hidden-coverage"])
    assert any("Lakeside Health" in s for s in d["steps"])
    assert d["open"] == ["other_coverage"]


def test_prior_auth_packet_lists_missing_document():
    c = BY_ID["auth-required"]
    packet = extract.decide(extract.read_v2(c), c)["prior_auth_packet"]
    assert [p["document"] for p in packet if not p["attached"]] == ["progress note"]


def test_model_cannot_invent_or_raise_confidence():
    c = BY_ID["clean"]
    fields = extract.read_v2(c)
    notes = model.merge(c, fields, {
        "copay": {"value": "99", "quote": "Outpatient therapy copay: $25"},
        "visits": {"value": "50", "quote": "50 visits left"},
    })
    verdicts = {n["field"]: n["verdict"] for n in notes}
    assert verdicts["Therapy copay ($)"] == "disagrees" and verdicts["Therapy visits remaining"] == "rejected"
    assert by_name(fields)["copay"]["confidence"] < extract.THRESHOLD
    assert by_name(fields)["visits"]["value"] == "22"


def test_model_unavailable_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/run", json={"case": "clean", "use_model": True}).json()
    assert r["model"]["used"] is False and r["route"] == "file"


def test_model_reply_is_used(monkeypatch):
    reply = {"copay": {"value": "25", "quote": "Outpatient therapy copay: $25"}}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": json.dumps(reply), "tier": "t", "model": "m", "label": ""})
    r = client.post("/api/run", json={"case": "clean", "use_model": True}).json()
    assert r["model"]["used"] and any(n["verdict"] == "agrees" for n in r["model"]["notes"])


def test_person_confirms_then_files():
    r = client.post("/api/run", json={"case": "stale-card"}).json()
    assert client.post("/api/file", json={"run": r["id"]}).status_code == 409
    r = client.post("/api/confirm", json={"run": r["id"], "field": "copay", "value": "40"}).json()
    assert r["route"] == "file"
    assert client.post("/api/file", json={"run": r["id"]}).json()["filed"] is True
    assert client.get("/api/filed").json()[-1]["confirmed_by_person"] == ["Therapy copay ($)"]


def test_pasted_text_and_empty_text_go_to_a_person():
    assert client.post("/api/run", json={}).json()["route"] == "person"
    r = client.post("/api/run", json={"page": "Coverage status: Active"}).json()
    assert r["route"] == "person" and r["questions"]


def test_gate_and_baseline():
    res = evaluate.run()
    assert res["gate"]
    assert res["versions"]["v1 first match"]["filed_that_should_not_be"] > 0


def test_pages():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.post("/api/run", json={"case": "nope"}).status_code == 404
