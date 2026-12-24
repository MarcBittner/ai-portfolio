import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pipeaudit.api import app
from pipeaudit.desk import Desk, Refused


def consolidated() -> Desk:
    d = Desk()
    d.decide("missed_visits", "missed_only", "t")
    d.decide("weight_lb", "median", "t")
    d.retire()
    return d


def test_audit_finds_skew_redundancy_manual_step_and_orphan():
    kinds = {f["kind"] for f in Desk().audit()["findings"]}
    assert kinds == {"Manual step", "Nothing reads it", "Redundant", "Training and serving differ"}


def test_retire_needs_both_decisions():
    d = Desk()
    d.decide("weight_lb", "median", "t")
    with pytest.raises(Refused):
        d.retire()


def test_week_holds_bad_batches_until_fixed_and_retested():
    d = consolidated()
    assert d.release("t")["deployed"]
    assert d.next_batch()["state"] == "scored"
    assert d.next_batch()["state"] == "held"
    with pytest.raises(Refused):
        d.next_batch()
    assert not d.release("t")["deployed"]
    d.fix("kg", "north", "t")
    assert d.release("t")["deployed"]
    assert d.next_batch()["state"] == "held"
    d.fix("status", "no_access", "t")
    assert d.release("t")["deployed"]
    assert [b["state"] for b in d.batches] == ["scored"] * 3


def test_a_fix_that_rewrites_old_rows_is_blocked():
    d = consolidated()
    d.release("t")
    d.rules["kg_sources"] = [{"source": "north", "from_episode": 0}]
    assert not d.release("t")["deployed"]


def test_zero_for_blank_weight_is_blocked_at_release():
    d = Desk()
    d.decide("missed_visits", "missed_only", "t")
    d.decide("weight_lb", "zero", "t")
    d.retire()
    assert not d.release("t")["deployed"]


def test_notebook_runs():
    nb = json.loads((Path(__file__).parents[1] / "notebooks" / "pipeline_audit.ipynb").read_text())
    scope: dict = {}
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            exec("".join(cell["source"]), scope)


def test_api_visitors_are_separate_and_mcp_answers():
    c = TestClient(app)
    a, b = {"x-visitor": "a"}, {"x-visitor": "b"}
    c.post("/api/decide", json={"column": "weight_lb", "option": "median", "who": "t"}, headers=a)
    assert c.get("/api/parity", headers=b).json()["rules"] == {}
    assert c.post("/api/release", json={"who": "t"}, headers=b).status_code == 409
    assert "no-store" in c.get("/api/runbook", headers=a).headers["cache-control"]
    listed = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert len(listed["result"]["tools"]) == 3
    call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "audit_pipelines"}}
    assert "Redundant" in c.post("/mcp", json=call).json()["result"]["content"][0]["text"]
