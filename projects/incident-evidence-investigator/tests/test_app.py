import time

from fastapi.testclient import TestClient

from iei import evaluate, graphstore, llm, pipeline, retrieval
from iei.api import app

client = TestClient(app)


def wait(run):
    for _ in range(200):
        body = client.get(f"/api/runs/{run}").json()
        if body["state"] != "running":
            return body
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def start(**kw):
    return wait(client.post("/api/runs", json={"incident": "INC-214", "use_model": False} | kw).json()["run"])


def test_cypher_finds_the_controls_for_the_asset():
    assert ("voltage-test", "P-SW") in graphstore.required_controls("INC-214")


def test_run_pauses_for_review_then_reports_only_accepted_causes():
    run = start()
    assert run["state"] == "awaiting review" and run["report"] is None
    ids = [t["id"] for t in run["threads"]]
    assert {"switching-order", "voltage-test", "remote-racking"} <= set(ids)
    decisions = {i: "accept" if i == "switching-order" else "reject" for i in ids}
    done = client.post(f"/api/runs/{run['run']}/review", json={"decisions": decisions}).json()
    accepted, open_part = done["report"].split("Open questions")
    assert "diagram" in accepted and "Absence-of-voltage" in open_part
    assert client.post(f"/api/runs/{run['run']}/review", json={"decisions": decisions}).status_code == 409


def test_partial_review_is_refused():
    run = start()
    assert client.post(f"/api/runs/{run['run']}/review", json={"decisions": {}}).status_code == 422


def test_graph_retrieval_surfaces_the_repeat_that_plain_search_misses():
    def repeats(mode):
        return [t for t in start(mode=mode)["threads"] if t["repeat_of"]]

    assert [t["id"] for t in repeats("hybrid+graph")] == ["switching-order"]
    assert not repeats("keyword")


def test_single_source_thread_triggers_one_more_search():
    steps = [s["step"] for s in start()["trace"]]
    assert steps.count("Search again") == 1


def test_model_statements_are_gated(monkeypatch):
    def stub(system, prompt, visitor=""):
        if "Switching order" in prompt:
            return {"text": "The work system served a superseded diagram [E-04].", "model": "stub"}
        return {"text": "The technician was careless [E-01].", "model": "stub"}

    monkeypatch.setattr(llm, "chat", stub)
    threads = {t["id"]: t for t in start(use_model=True)["threads"]}
    assert threads["switching-order"]["written_by"] == "model"
    assert threads["voltage-test"]["written_by"] == "rules"
    assert "blames" in threads["voltage-test"]["rejected_draft"]["why"]


def test_model_outage_falls_back_to_rules(monkeypatch):
    def down(*a, **k):
        raise RuntimeError("model endpoint unavailable")

    monkeypatch.setattr(llm, "chat", down)
    run = start(use_model=True)
    assert run["state"] == "awaiting review" and "Model not used" in run["model_note"]


def test_gate_traps():
    assert [c["got"] for c in evaluate.traps()] == [c["expected"] for c in evaluate.traps()]


def test_graph_mode_keeps_every_labelled_record_and_cause():
    rows = [r for r in evaluate.run()["retrieval"] if r["mode"] == "hybrid+graph"]
    assert len(rows) == len(pipeline.INCIDENTS)
    for r in rows:
        assert r["causes_found"] == r["causes_expected"], r
        assert r["evidence_found"] == r["evidence_expected"], r


def test_search_is_scoped_to_the_case():
    hits = retrieval.search("INC-221", "coolant alarm breaker sling", "hybrid")
    assert all(retrieval.BY_ID[h["id"]]["case"] in ("", "INC-221") for h in hits)
