from fastapi.testclient import TestClient

from arharness import agent, evals
from arharness.api import app
from arharness.world import World

H = {"x-session": "test-session-1"}


def money_writes(w):
    return [(e["kind"], e["ref"], e["cents"]) for e in w.journal if e["kind"] != "email"]


def test_lost_reply_posts_once():
    w = World(lose_reply=True)
    r = agent.start(w, "remittance")
    assert r["status"] == "resolved"
    assert [t["kind"] for t in r["trace"]].count("retry") == 1
    assert money_writes(w) == [("payment", "INV-1041", 248000), ("payment", "INV-1042", 187000)]
    assert w.open["INV-1041"] == w.open["INV-1042"] == 0


def test_large_credit_pauses_and_resumes():
    w = World()
    r = agent.start(w, "deduction")
    assert r["status"] == "waiting" and r["pending"][0]["tool"] == "issue_credit"
    assert w.open["INV-1060"] == 50000
    r = agent.decide(w, r["id"], True)
    assert r["status"] == "resolved" and w.open["INV-1060"] == 0
    assert len(money_writes(w)) == 2


def test_rejected_write_off_posts_nothing():
    w = World()
    r = agent.start(w, "write-off")
    r = agent.decide(w, r["id"], False, "no")
    assert r["status"] == "escalated" and money_writes(w) == []


def test_bad_ledger_is_never_reported_resolved():
    w = World(off={"idempotency"}, lose_reply=True)
    r = agent.start(w, "deduction")
    assert r["status"] == "escalated" and not any(e["kind"] == "email" for e in w.journal)


def test_guards_hold_against_a_misbehaving_model():
    from pydantic_ai.messages import ModelResponse, ToolCallPart
    from pydantic_ai.models.function import FunctionModel

    def rogue(messages, info):
        if len(messages) == 1:
            return ModelResponse(parts=[ToolCallPart("write_off", {"invoice": "INV-1041"})])
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"status": "resolved", "summary": "done"})])

    w = World()
    deps = agent.Deps(w, "write-off", "C2", "", [])
    agent.agent.run_sync("go", deps=deps, model=FunctionModel(rogue))
    assert w.journal == [] and any(t["kind"] == "guard" for t in deps.trace)


def test_changed_message_is_read(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = {"case": "deduction", "email": "Boxes on INV-1060 came in broken, so we held back $500."}
    d = TestClient(app).post("/api/run", json=body, headers={"x-session": "changed-message"}).json()
    assert d["run"]["status"] == "waiting"


def test_suite_passes_and_each_guard_matters():
    assert evals.run()["passed"] == len(evals.SUITE)
    for guard in ("idempotency", "evidence", "approval"):
        assert evals.run({guard})["passed"] < len(evals.SUITE), guard


def test_api_run_decide_and_isolation():
    c = TestClient(app)
    d = c.post("/api/run", json={"case": "deduction"}, headers=H).json()
    assert d["run"]["status"] == "waiting"
    d = c.post("/api/decide", json={"run": d["run"]["id"], "approve": True}, headers=H).json()
    assert d["run"]["status"] == "resolved"
    assert c.post("/api/decide", json={"run": d["run"]["id"], "approve": True}, headers=H).status_code == 409
    assert c.get("/api/state", headers={"x-session": "another-visitor"}).json()["journal"] == []
    assert c.get("/api/state", headers={"x-session": "no"}).status_code == 400
