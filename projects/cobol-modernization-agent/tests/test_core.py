import json
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from modernizer import agent, cobol, evaluate, gate, llm
from modernizer.api import app
from modernizer.programs import PROGRAMS
from modernizer.translate import translate

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_cobol_cuts_unless_rounded():
    fee, _ = cobol.run(PROGRAMS["late-fee"], {"balance": "333.99", "days_late": 11, "tier": "Z"})
    assert fee == Decimal("5.00")
    fee, _ = cobol.run(PROGRAMS["late-fee"], {"balance": "1234.56", "days_late": 11, "tier": "Z"})
    assert fee == Decimal("18.51")
    net, _ = cobol.run(PROGRAMS["order-discount"], {"amount": "1000.10", "years": 0, "region": "Z"})
    assert net == Decimal("950.10")


@pytest.mark.parametrize("key", list(PROGRAMS))
def test_translation_matches_legacy(key):
    assert gate.review(translate(PROGRAMS[key]), PROGRAMS[key])["passed"]


def test_gate_eval_has_no_misses():
    result = evaluate.evaluate()
    assert result["passed"], result


@pytest.mark.parametrize("body", [
    "import os\n    return 0",
    "return ().__class__",
    "return open('/etc/passwd')",
    "while True:\n        pass",
    "return 'a' * 10",
    "x = 'ab'\n    x = x + x\n    return x",
    "return 9 ** 9",
])
def test_hostile_drafts_never_do_harm(body):
    source = f"def run(balance, days_late, tier):\n    {body}\n"
    report = gate.review(source, PROGRAMS["late-fee"])
    assert not report["passed"]
    if report["parity"]:
        assert report["parity"]["mismatched"] == report["parity"]["cases"]


def test_bad_model_draft_is_repaired_then_replaced(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    wrong = "```python\ndef run(balance, days_late, tier):\n    return Decimal('0')\n```"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": wrong, "tier": "fallback", "model": "m", "label": ""})
    out = agent.start("late-fee")
    assert [a["author"] for a in out["attempts"]] == ["model", "model", "deterministic translator"]
    assert out["report"]["passed"] and not out["released"]


def test_run_waits_for_approval():
    out = client.post("/api/run", json={"program": "overtime"}).json()
    assert out["released"] is False
    done = client.post(f"/api/runs/{out['run_id']}/approve").json()
    assert done["released"] is True
    assert client.post("/api/runs/nope/approve").status_code == 404


def test_mcp_tools():
    def rpc(method, params=None):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()

    assert len(rpc("tools/list")["result"]["tools"]) == 3
    call = rpc("tools/call", {"name": "extract_rules", "arguments": {"program": "late-fee"}})["result"]
    assert json.loads(call["content"][0]["text"])[0]["line"] == 7
    assert client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202


def test_pages():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert [r["program"] for r in client.get("/api/roadmap").json()][0] == "late-fee"
