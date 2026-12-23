import pytest
from fastapi.testclient import TestClient

from rxruntime import api
from rxruntime.evals import run_checks
from rxruntime.runtime import Refused, approve, run

SILENT = lambda _s, _p: None


def test_every_release_check_passes():
    rows = run_checks()
    assert len(rows) == 18 and all(r["passed"] for r in rows)


def test_model_cannot_write_or_borrow_another_agents_tool():
    r = run("diversion", "northfield", SILENT, forced_reply="file_price_dispute")
    assert r["steps"][0]["tool"] == "find_cabinet_variances"
    assert "not allowed" in r["steps"][0]["refused"]["reason"]
    r = run("diversion", "northfield", lambda _s, _p: "open_review_case")
    assert "approval" in r["steps"][0]["refused"]["reason"]
    assert "open_review_case" not in [s["tool"] for s in r["steps"]]


def test_model_choice_is_used_when_allowed():
    r = run("shortage", "northfield", lambda _s, p: "get_stock_on_hand" if "get_stock_on_hand:" in p else "nonsense")
    assert r["steps"][0] == {**r["steps"][0], "tool": "get_stock_on_hand", "chosen_by": "model"}


def test_shared_stock_tool_gives_each_hospital_its_own_answer():
    assert "runs out before" in run("shortage", "northfield", SILENT)["summary"]
    assert "lasts until" in run("shortage", "lakeside", SILENT)["summary"]


def test_write_runs_once_and_only_after_approval():
    r = run("purchasing", "northfield", SILENT)
    assert "$3,758.00" in r["summary"]
    assert approve(r, "you")["status"] == "done"
    with pytest.raises(Refused):
        approve(r, "you")


def test_disabled_agent_reads_nothing():
    r = run("purchasing", "lakeside", SILENT)
    assert r["status"] == "blocked" and r["steps"] == [] and r["pending"] is None


def test_api_run_then_approve(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(api.app)
    assert c.get("/health").status_code == 200
    r = c.post("/api/runs", json={"agent": "diversion", "hospital": "northfield"}).json()
    assert c.post(f"/api/runs/{r['id']}/approve").json()["status"] == "done"
    assert c.post(f"/api/runs/{r['id']}/approve").status_code == 409
    assert c.post("/api/runs", json={"agent": "x", "hospital": "northfield"}).status_code == 404
