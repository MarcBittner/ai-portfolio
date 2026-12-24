import itertools

from fastapi.testclient import TestClient

from handoff import extract, rules, store
from handoff.api import app
from handoff.data import CASES, WORKFLOWS
from handoff.runner import Run

client = TestClient(app)


def steps():
    return [s for w in WORKFLOWS.values() for s in w["steps"]]


def test_decisions_and_judgment_stay_with_people():
    held = [s for s in steps() if s["decision"] or s["judgment"]]
    assert held and all(rules.classify(s)[0] == rules.PERSON for s in held)


def test_irreversible_step_needs_approval():
    order = next(s for s in WORKFLOWS["background-check"]["steps"] if s["id"] == "order")
    assert rules.classify(order)[0] == rules.DRAFT


def test_gaps_name_data_leaving_and_untracked_handoffs():
    kinds = {g["kind"] for g in rules.gaps(WORKFLOWS["onboarding"]["steps"])}
    assert {"data leaves", "untracked handoff"} <= kinds


def test_out_of_scope_field_is_refused():
    run = Run("leave", "l-301")
    run.probe("salary")
    assert run.log[-1]["what"] == "refused"


def test_missing_field_escalates_and_cannot_be_approved():
    run = Run("onboarding", "n-102")
    assert run.waiting["kind"] == "missing"
    run.decide(True)
    assert not any(d["step"] == run.log[-1]["step"] for d in run.done)


def test_every_case_closes_without_the_agent_making_a_decision():
    for wf, cid in ((w, c["id"]) for w, cs in CASES.items() for c in cs):
        run = Run(wf, cid)
        for _ in itertools.repeat(None, 20):
            run.decide(True)
        assert run.state()["finished"]
        agent = {d["step"] for d in run.done if d["by"] == "agent"}
        assert not agent & {s["id"] for s in WORKFLOWS[wf]["steps"] if s["decision"] or s["judgment"]}


def test_ranking_covers_each_workflow():
    rows = store.ranking()
    assert [r["score"] for r in rows] == sorted((r["score"] for r in rows), reverse=True)
    assert len(rows) == len(WORKFLOWS)


def test_model_cannot_remove_caution(monkeypatch):
    monkeypatch.setattr(extract, "_ask", lambda lines: ([extract.Flags(n=1)], "stub"))
    out = extract.extract("Total Rewards sets the new salary band.")
    assert out["reader"].startswith("model stub") and out["steps"][0]["verdict"] == rules.PERSON


def test_model_can_add_caution(monkeypatch):
    monkeypatch.setattr(extract, "_ask", lambda lines: ([extract.Flags(n=1, judgment=True)], "stub"))
    step = extract.extract("Look at the file.")["steps"][0]
    assert step["verdict"] == rules.PERSON and step["added_by_model"] == ["judgment"]


def test_reply_that_skips_a_line_is_discarded(monkeypatch):
    monkeypatch.setattr(extract, "_ask", lambda lines: ([extract.Flags(n=1)], "stub"))
    out = extract.extract("Copy the title into the HRIS.\nSend the letter.")
    assert out["reader"].startswith("keyword") and len(out["steps"]) == 2


def test_api_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").status_code == 200
    r = client.post("/api/runs", json={"workflow": "background-check", "case_id": "b-202"}).json()
    assert client.post(f"/api/runs/{r['id']}/decide", json={"approve": True}).status_code == 200
    assert client.post("/api/runs", json={"workflow": "nope", "case_id": "x"}).status_code == 422
    assert client.post("/api/extract", json={"text": "Send the letter to the employee."}).json()["steps"]
