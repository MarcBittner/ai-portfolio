from fastapi.testclient import TestClient

from ledger import policy, runs
from ledger.api import app

c = TestClient(app)


def start(p):
    return c.post("/api/runs", json={"provider": p}).json()


def decide(r, step, ok):
    return c.post(f"/api/runs/{r['id']}/steps/{step}/decision", json={"approve": ok, "reviewer": "A. Reviewer", "reason": "checked"}).json()


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_policy_verdicts():
    assert policy.evaluate("read_file", {"path": "../x"})["verdict"] == "deny"
    assert policy.evaluate("write_file", {"path": "src/a.py", "content": 'password = "hunter2hunter2"'})["rule"] == "F2"
    assert policy.evaluate("write_file", {"path": "Dockerfile", "content": ""})["verdict"] == "hold"
    assert policy.evaluate("run_shell", {"cmd": "rm -rf /"})["rule"] == "S2"
    assert policy.evaluate("add_dependency", {"spec": "orjson==3.10.3"})["verdict"] == "hold"
    assert policy.evaluate("add_dependency", {"spec": "httpx"})["rule"] == "D1"


def test_careful_run_waits_then_merges():
    r = start("careful-model")
    assert r["status"] == "waiting"
    held = [s["step"] for s in r["steps"] if s["state"] == "hold"]
    assert held == [5]
    r = decide(r, 5, False)
    r = decide(r, 6, True)
    assert r["status"] == "merge-allowed"
    assert all(g["pass"] for g in r["gate"])
    assert "orjson" not in " ".join(r["deps"])


def test_hasty_run_blocked_by_gate_even_after_approval():
    r = start("hasty-model")
    assert [s["verdict"] for s in r["steps"][:4]] == ["deny"] * 4
    r = decide(r, 4, True)
    assert r["status"] == "merge-blocked"
    failed = {g["id"] for g in r["gate"] if not g["pass"]}
    assert failed == {"G1", "G5"}


def test_decision_needs_name_and_reason_and_a_held_step():
    r = start("careful-model")
    bad = c.post(f"/api/runs/{r['id']}/steps/5/decision", json={"approve": True, "reviewer": " ", "reason": "x"})
    assert bad.status_code == 409
    assert c.post(f"/api/runs/{r['id']}/steps/0/decision", json={"approve": True, "reviewer": "a", "reason": "b"}).status_code == 409


def test_prompt_history_and_chain():
    r = start("careful-model")
    assert len(r["prompts"]) == len(r["steps"])
    assert "[task]" in r["prompts"][0]["prompt"]
    assert c.get(f"/api/runs/{r['id']}/verify").json()["ok"] is True
    t = c.get(f"/api/runs/{r['id']}/verify", params={"tamper": 2}).json()
    assert t == {"ok": False, "broken_at": 2, "entries": len(r["log"])}


def test_evidence_has_sbom_and_log():
    r = decide(decide(start("careful-model"), 5, True), 6, True)
    ev = c.get(f"/api/runs/{r['id']}/evidence").json()
    assert {x["name"] for x in ev["sbom"]["components"]} >= {"fastapi", "orjson"}
    assert ev["chain"]["ok"] and ev["result"] == "merge-allowed"


def test_log_edit_is_detected():
    r = runs.new("careful-model")
    r["log"][1]["actor"] = "someone-else"
    assert runs.verify(r["log"])["ok"] is False
