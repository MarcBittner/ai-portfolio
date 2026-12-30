import os
import tempfile

os.environ["HARNESS_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["HARNESS_STEP_SECONDS"] = "0"
os.environ["HARNESS_LEASE"] = "0"
os.environ.pop("LLM_GATEWAY_URL", None)

from fastapi.testclient import TestClient  # noqa: E402

from harness import mapper, store  # noqa: E402
from harness.api import app  # noqa: E402

c = TestClient(app)
UNKNOWN = "the customer has 2 previous accidents"


def who(ws, **more):
    return {"ws": ws * 32, "tenant": "cedar", **more}


def post(path, ws, **more):
    return c.post(path, json=who(ws, **more))


def drain(worker="w1"):
    while store.tick(worker):
        pass


def accept(ws):
    proposal = post("/api/propose", ws, text=UNKNOWN).json()
    return post("/api/accept", ws, text=UNKNOWN, step=proposal["step"])


def state(ws):
    return c.get("/api/state", params=who(ws)).json()


def test_unknown_sentence_stops_the_run_until_a_person_accepts():
    assert state("a")["unknown"] == [UNKNOWN]
    assert post("/api/run", "a").status_code == 422
    assert accept("a").json()["maps"] == {UNKNOWN: "2 prior claims"}
    assert post("/api/run", "a").status_code == 200


def test_flaky_scenario_blocks_until_set_aside_with_a_reason():
    accept("b")
    post("/api/run", "b", repeats=30)
    drain()
    gate = state("b")["gate"]
    assert [r["state"] for r in gate["rows"]] == ["stable", "stable", "flaky"]
    assert not gate["promote"]
    assert c.get("/api/gate", params=who("b")).status_code == 409
    flaky = gate["rows"][2]["name"]
    assert post("/api/quarantine", "b", name=flaky).status_code == 422
    assert post("/api/quarantine", "b", name=gate["rows"][0]["name"], reason="x").status_code == 422
    assert post("/api/quarantine", "b", name=flaky, reason="partner sandbox is slow").json()["gate"]["promote"]
    assert c.get("/api/gate", params=who("b")).status_code == 200


def test_edited_spec_needs_a_new_run():
    accept("c")
    text = state("c")["spec"].replace("within 800 ms", "within 1200 ms")
    post("/api/spec", "c", spec=text)
    post("/api/run", "c", repeats=10)
    drain()
    assert state("c")["gate"]["promote"]
    after = post("/api/spec", "c", spec=text.replace("under 900", "under 100")).json()
    assert not after["gate"]["promote"] and after["gate"]["run"] is None


def test_lost_worker_resumes_without_repeating_steps():
    accept("d")
    post("/api/run", "d", repeats=5)
    for _ in range(7):
        store.tick("w1")
    assert post("/api/crash", "d").status_code == 200
    drain("w2")
    s = state("d")
    run = s["runs"][0]
    assert (run["status"], run["cursor"], run["resumed"]) == ("done", run["total"], 1)
    assert any("w2 resumed at step 8 " in e["text"] for e in s["events"])
    assert [r["of"] for r in s["gate"]["rows"]] == [5, 5, 5]


def test_one_tenant_cannot_starve_another_and_workspaces_are_apart():
    accept("e")
    post("/api/run", "e", repeats=30)
    c.post("/api/run", json={"ws": "e" * 32, "tenant": "lumen", "repeats": 2})
    for _ in range(40):
        store.tick("w1")
    lumen = c.get("/api/state", params={"ws": "e" * 32, "tenant": "lumen"}).json()
    assert lumen["runs"][0]["status"] == "done"
    assert state("e")["runs"][0]["status"] == "running"
    assert state("f")["runs"] == [] and state("f")["events"] == []
    drain()


def test_bad_input_names_the_field():
    for spec_text, part in (("Feature: x\n", "no Scenario"), ("Scenario: a\n  nonsense\n", "line 2")):
        r = post("/api/spec", "9", spec=spec_text)
        assert r.status_code == 422 and part in r.json()["detail"]
    assert post("/api/run", "9", repeats=999).status_code == 422
    assert post("/api/accept", "9", text=UNKNOWN, step="quote-nope").status_code == 422


def test_model_answer_outside_the_library_is_not_used(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://unused.invalid")
    monkeypatch.setattr(mapper, "_ask_model", lambda *a: ("delete_everything", 12))
    p = mapper.propose(UNKNOWN, "v")
    assert p["step"] == "claims" and p["source"].startswith("word rules") and p["tokens"] == 12


def test_a_model_call_that_finds_nothing_is_still_counted(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://unused.invalid")
    monkeypatch.setattr(mapper, "_ask_model", lambda *a: ("none", 9))
    state("7")
    post("/api/propose", "7", text=UNKNOWN)
    assert state("7")["cost"] == {"model_calls": 1, "tokens": 9, "reused": 0}
