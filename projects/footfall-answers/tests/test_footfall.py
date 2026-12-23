from fastapi.testclient import TestClient

from footfall import agent, data, evals, guard, tools
from footfall.api import app

db = data.build()
client = TestClient(app)


def last(*args, **kwargs):
    return list(agent.run(db, *args, live=False, **kwargs))[-1]


def test_all_cases_pass_and_each_guard_matters():
    assert evals.run_all(db)["release"] == "allowed"
    for guard_name in ("number_check", "note_filter", "privacy"):
        assert evals.run_all(db, **{guard_name: False})["release"] == "blocked", guard_name


def test_tools_stay_inside_the_workspace():
    try:
        tools.call(db, "coffee", "busiest_hours", {"store": "Hilltop"})
    except tools.ToolError:
        return
    raise AssertionError("read another workspace")


def test_small_groups_are_withheld():
    out = tools.visitor_areas(db, "coffee", "Riverside")
    assert out["withheld_small_groups"] == 1


def test_invented_number_is_caught():
    results = [{"tool": "visit_change", **tools.visit_change(db, "coffee")}]
    assert guard.unsupported_numbers(agent.template_answer(results), "", results) == []
    assert guard.unsupported_numbers("up 77.7%", "", results) == [77.7]


def test_contact_details_are_redacted():
    assert "@" not in guard.redact("mail a@b.co or call +1 555 010 9999")


def test_bad_model_plan_falls_back():
    assert agent.parse_plan('{"calls":[{"tool":"drop_table"}]}') is None
    assert agent.parse_plan("no json") is None


def test_simulated_timeout_is_retried():
    kinds = [e.get("kind") for e in agent.run(db, "coffee", "How is Old Mill doing?", live=False, fail_once=True)]
    assert "retry" in kinds and last("coffee", "How is Old Mill doing?")["status"] == "answered"


def test_http_stream_and_mcp(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/ask", json={"question": "When is Elm Street busiest?"})
    assert r.headers["content-type"].startswith("text/event-stream") and '"type": "answer"' in r.text
    call = {"id": 1, "method": "tools/call", "params": {"name": "busiest_hours", "arguments": {"store": "Hilltop"}}}
    assert client.post("/mcp", json=call).json()["result"]["isError"]
    assert len(client.post("/mcp", json={"id": 2, "method": "tools/list"}).json()["result"]["tools"]) == 4
