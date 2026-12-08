import pytest
from fastapi.testclient import TestClient

from clusterplan import adr, evalrun
from clusterplan.api import app
from clusterplan.data import seed
from clusterplan.planner import Session

client = TestClient(app)


def h(sid):
    return {"x-session": sid}


def test_apply_requires_approval():
    s = Session()
    s.analyze()
    with pytest.raises(PermissionError, match="approval is required"):
        s.apply("C1")


def test_oversized_change_cannot_be_approved():
    s = Session()
    c = s.propose([t.name for t in s.tenants], "kamaji")
    assert not c.blast["ok"]
    with pytest.raises(PermissionError, match="blast-radius"):
        s.approve(c.id)


def test_infeasible_target_rejected():
    s = Session()
    with pytest.raises(ValueError, match="hard isolation"):
        s.propose(["cobalt-health"], "vcluster")


def test_api_flow_and_session_isolation():
    r = client.post("/api/analyze", headers=h("a")).json()
    assert len(r["changes"]) == 4
    assert client.post("/api/changes/C1/apply", headers=h("a")).status_code == 409
    assert client.post("/api/changes/C1/approve", headers=h("a")).status_code == 200
    done = client.post("/api/changes/C1/apply", headers=h("a")).json()
    assert {f["id"] for f in done["findings"]} == {"crd-conflict", "isolation-breach",
                                                   "gpu-overcommit"}
    other = client.get("/api/state", headers=h("b")).json()
    assert len(other["findings"]) == 5
    assert [a["action"] for a in done["audit"]][-2:] == ["approve", "apply (simulated)"]


def test_api_oversized_blocked():
    client.post("/api/analyze", headers=h("c"))
    names = [t.name for t in seed()]
    r = client.post("/api/propose", json={"tenants": names, "target": "kamaji"}, headers=h("c"))
    cid = r.json()["changes"][-1]["id"]
    assert r.json()["changes"][-1]["blast"]["ok"] is False
    assert client.post(f"/api/changes/{cid}/approve", headers=h("c")).status_code == 409


def test_unknown_change_404_and_health():
    assert client.post("/api/changes/Z9/approve", headers=h("d")).status_code == 404
    assert client.get("/health").json()["status"] == "ok"


def test_grounding_check():
    prompt = adr.prompt_text(adr.facts(seed()))
    ok, _ = adr.grounded("Moving the heavy callers cuts load to 389 qps. - risk one is churn "
                         "during migration of delta-ci. - another risk.", prompt, seed())
    assert ok
    assert not adr.grounded("Load drops by 9999 qps because of the move overall.", prompt,
                            seed())[0]
    assert not adr.grounded("Move atlas-prod somewhere else to reduce the pressure now.",
                            prompt, seed())[0]


def test_adr_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = adr.draft(seed())
    assert d["source"]["kind"] == "deterministic"
    assert adr.grounded(d["prose"], d["grounding_prompt"], seed())[0]


def test_adr_uses_gateway_text_when_grounded(monkeypatch):
    prompt = adr.prompt_text(adr.facts(seed()))
    good = ("The heavy callers leave the shared plane so load drops to 389 qps and stays "
            "under capacity.\n- Migration of delta-ci is disruptive.\n- More control planes.")
    monkeypatch.setattr(adr.llm, "complete",
                        lambda *a, **k: adr.llm.Completion(good, "fallback", "Qwen2.5-3B", "q"))
    d = adr.draft(seed())
    assert d["prose"] == good and d["source"]["kind"] == "llm"
    assert "389" in prompt


def test_adr_rejects_ungrounded_gateway_text(monkeypatch):
    bad = "Migrate atlas-prod and cut 9999 qps from the cluster right away, no risk at all."
    monkeypatch.setattr(adr.llm, "complete",
                        lambda *a, **k: adr.llm.Completion(bad, "free", "", "m"))
    d = adr.draft(seed())
    assert d["source"]["kind"] == "deterministic" and "rejected" in d["source"]["label"]


def test_eval_gate_passes():
    r = evalrun.run()
    assert evalrun.check(r) == []
    assert r["model_accuracy"] == 0.875
    assert r["model_misses"] == {"flux-batch": ("shared", "vcluster")}


def test_grounding_rejects_cost_falls():
    prompt = adr.prompt_text(adr.facts(seed()))
    ok, why = adr.grounded("Load drops under capacity.\n- Beacon-inference cost drops "
                           "unexpectedly after the move.\n- Another risk to plan for.",
                           prompt, seed())
    assert not ok and "cost" in why
