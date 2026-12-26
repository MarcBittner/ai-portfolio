import json

import httpx
import pytest
from fastapi.testclient import TestClient

from recheck import note
from recheck.design import load
from recheck.main import app
from recheck.samples import SAMPLES

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def body(name="returns", **more):
    return {"approved": SAMPLES[name]["approved"], "now": SAMPLES[name]["now"], **more}


def told(r):
    return {m["change"] for m in r["matches"]}


def answer(monkeypatch, content, status=200):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        return httpx.Response(status, json={"choices": [{"message": {"content": content}}], "model": "tiny"})

    monkeypatch.setattr(note, "TRANSPORT", httpx.MockTransport(handler))
    return seen


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Which AI approvals still hold" in client.get("/").text
    assert client.get("/nothing").status_code == 404


def test_queue_counts_and_answers_to_a_tighter_standard():
    q = client.post("/api/queue", json={}).json()
    assert [s["verdict"] for s in q["systems"]] == ["stop"] * 3 + ["retest"] * 2 + ["holds"] * 2
    tight = client.post("/api/queue", json={"limits": {"refund": 100, "keep_days": 14, "weeks": 12}}).json()
    assert {s["id"]: s["verdict"] for s in tight["systems"]}["applicants"] == "stop"


def test_two_visitors_do_not_see_each_other():
    mine = {"demand": {"approved": SAMPLES["demand"]["approved"], "now": SAMPLES["demand"]["approved"], "results": []}}
    a = client.post("/api/queue", json={"states": mine}).json()
    b = client.post("/api/queue", json={}).json()
    pick = lambda q: next(s["verdict"] for s in q["systems"] if s["id"] == "demand")  # noqa: E731
    assert (pick(a), pick(b)) == ("holds", "retest")


def test_guided_path_refuse_repair_test_approve_and_lose_it_again():
    no = client.post("/api/approve", json=body())
    assert no.status_code == 409 and len(no.json()["reasons"]) == 4
    first = client.post("/api/check", json=body()).json()
    fixed = first["options"][0]["design"]
    second = client.post("/api/check", json=body(now=fixed)).json()
    assert second["verdict"] == "retest"
    results = [{"kind": t["kind"], "score": 0.97, "facts": t["facts"]} for t in second["tests"]]
    low = client.post("/api/approve", json=body(now=fixed, results=results))
    assert low.status_code == 409 and low.json()["reasons"] == ["Attack test is below its pass mark."]
    results.append({"kind": "attack", "score": 0.99, "facts": second["tests"][1]["facts"]})
    yes = client.post("/api/approve", json=body(now=fixed, results=results))
    assert yes.status_code == 200
    later = client.post("/api/check", json={"approved": yes.json()["design"], "now": SAMPLES["returns"]["now"]}).json()
    assert later["verdict"] == "stop"
    assert [f["causes"] for f in later["findings"]] == [["email.recipient"], ["traces.keep_days"]]


def test_volume_edit_changes_the_advice():
    r = client.post("/api/check", json=body(volumes={"email": 10})).json()
    assert r["options"][0]["patches"][0]["pattern"] == "person_approves"
    assert load(r["now"]).parts["email"].per_week == 10


@pytest.mark.parametrize("change, says", [
    ({"now": "system: x\nparts: 5"}, "Version now"),
    ({"approved": ""}, "Approved version"),
    ({"now": "x" * 25_000}, "Version now: The file is over 20,000 characters."),
    ({"limits": {"refund": -1, "keep_days": 30, "weeks": 12}}, "refund"),
    ({"results": [{"kind": "quality", "score": 9, "facts": {}}]}, "score"),
    ({"volumes": {"nope": 4}}, "nope"),
])
def test_wrong_input_gets_a_sentence(change, says):
    r = client.post("/api/check", json=body(**change))
    assert r.status_code == 422 and says in r.json()["error"]


def test_nan_and_huge_bodies_are_refused():
    raw = json.dumps(body(volumes={"email": 1})).replace('"email": 1', '"email": NaN')
    assert client.post("/api/check", content=raw, headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/check", content=b"x" * 600_000).status_code == 413


def test_note_without_a_model_finds_what_was_not_told():
    r = client.post("/api/note", json=body(note=SAMPLES["returns"]["note"])).json()
    assert told(r) == {"+reviews", "assistant.prompt"} and r["by"] == "rules"


@pytest.mark.parametrize("name, untold", [
    ("outfits", set()), ("points", set()), ("applicants", {"writer.prompt"}), ("demand", set()),
    ("copywriter", set()), ("storesearch", set()),
])
def test_note_rules_on_the_other_samples(name, untold):
    r = client.post("/api/note", json=body(name, note=SAMPLES[name]["note"])).json()
    ids = {c["id"] for c in client.post("/api/check", json=body(name)).json()["changes"]}
    assert ids - told(r) == untold


def test_a_model_quote_must_stand_in_the_note(monkeypatch):
    seen = answer(monkeypatch, json.dumps({"matches": [
        {"change": "+reviews", "quote": "now reads product reviews"},
        {"change": "+email", "quote": "it can also send emails"},
        {"change": "made-up", "quote": "We also tidied up the prompt"},
        {"change": "assistant.prompt", "quote": "We also tidied up the prompt"},
    ]}))
    r = client.post("/api/note", json=body(note=SAMPLES["returns"]["note"])).json()
    assert r["by"] == "model" and r["refused"] == 2
    assert told(r) == {"+reviews", "assistant.prompt"}
    assert "model" in seen[0]


@pytest.mark.parametrize("content, status", [("not json", 200), ("[]", 200), ('{"matches": [3]}', 200), ("{}", 500), (None, 200)])
def test_a_broken_model_falls_back_to_the_rules(monkeypatch, content, status):
    answer(monkeypatch, content, status)
    r = client.post("/api/note", json=body(note=SAMPLES["returns"]["note"])).json()
    assert r["by"] == "rules" and r["why"]


def test_dead_gateway(monkeypatch):
    monkeypatch.setattr(note, "TRANSPORT", None)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/note", json=body(note="x reviews")).json()
    assert r["by"] == "rules" and "did not answer" in r["why"]
