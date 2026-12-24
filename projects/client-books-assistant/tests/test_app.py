import json

from fastapi.testclient import TestClient

from clientbooks import cost, evals, metrics, reason, signals
from clientbooks.api import app
from clientbooks.data import clients, q

web = TestClient(app)


def test_every_figure_retraces_to_its_rows():
    for c in clients():
        for key, _ in metrics.DEFINITIONS:
            assert reason.retraces(metrics.compute(key, c["id"])), (c["id"], key)


def test_retrace_catches_a_wrong_number():
    figure = metrics.compute("cash", "harbor")
    figure.value += 1
    assert not reason.retraces(figure)


def test_revenue_matches_a_plain_python_sum():
    start, end = metrics.last_full_month("juniper")
    rows = q("SELECT * FROM invoice WHERE client='juniper'")
    assert (start, end) == ("2026-11-01", "2026-11-30")
    assert metrics.compute("revenue", "juniper").value == sum(r["cents"] for r in rows if start <= r["issued"] <= end)


def test_says_it_does_not_know():
    got = reason.answer("What is their EBITDA margin?", "harbor")
    assert got["status"] == "unknown" and not got["figures"]


def test_stale_books_warn():
    assert reason.answer("What was payroll?", "pinecrest")["warnings"]


def test_invented_number_in_model_wording_is_rejected(monkeypatch):
    monkeypatch.setattr(reason.llm, "chat", lambda *a, **k: {"text": "They owe $999,999.", "model": "m", "label": "test"})
    got = reason.answer("How much is overdue?", "harbor", live=True)
    assert got["rejected"] and not got["summary"]


def test_model_cannot_override_a_refusal(monkeypatch):
    monkeypatch.setattr(reason.llm, "chat", lambda *a, **k: {"text": '{"metrics": ["cash"]}', "model": "m", "label": "test"})
    assert reason.answer("What is their credit score?", "harbor", live=True)["status"] == "unknown"


def test_signals_find_the_planted_changes():
    found = {(s["client"], s["kind"]) for s in signals.signals()}
    assert {("harbor", "overdue"), ("copperline", "spend"), ("brightwater", "spend"), ("summit", "concentration"),
            ("pinecrest", "stale")} <= found


def test_verdicts():
    assert evals.verdict(12, 0) == "better"
    assert evals.verdict(0, 12) == "worse"
    assert evals.verdict(3, 3) == "just different"
    assert evals.verdict(0, 0) == "same behaviour"
    assert evals.compare("v1", "v2")["verdict"] == "better"
    assert evals.compare("v2", "v3")["verdict"] == "just different"


def test_a_correction_becomes_a_case():
    correction = {"question": "How much went to staff?", "client": "harbor", "metrics": ["spend:payroll"]}
    body = {"a": "v1", "b": "v2", "corrections": [correction]}
    got = web.post("/api/evals", json=body).json()
    assert got["cases"][-1]["category"] == "banker corrections" and not got["cases"][-1]["ok"]


def test_routing_is_cheaper_than_the_strongest_model():
    rows = {r["policy"]: r["per_answer"] for r in cost.report()["rows"]}
    assert rows["Rules and templates only"] == 0 < rows["Routed"] < rows["Strongest model for everything"]


def test_mcp_tool_call():
    params = {"name": "get_figure", "arguments": {"client": "harbor", "metric": "cash"}}
    msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
    out = web.post("/mcp", json=msg).json()["result"]
    assert not out["isError"] and json.loads(out["content"][0]["text"])["row_count"] > 0


def test_pages_answer():
    assert web.get("/health").json()["status"] == "ok"
    assert "commercial bankers" in web.get("/").text
    assert web.get("/api/start").json()["signals"]
