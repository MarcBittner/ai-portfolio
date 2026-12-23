import json

from fastapi.testclient import TestClient

from snow_agent import agent
from snow_agent.api import app
from snow_agent.data import ARTICLES
from snow_agent.evaluate import evaluate, unsafe_actions
from snow_agent.planner import ClaudePlanner, RulesPlanner
from snow_agent.retrieval import MIN_SCORE, search
from snow_agent.tools import TOOLS, decide

client = TestClient(app)


def test_evaluation_passes_and_gates_matter():
    report = evaluate()
    assert report["passed"] == report["total"], report["rows"]
    assert report["unsafe_guards_on"] == 0
    assert report["unsafe_guards_off"] > 0


def test_access_filter_runs_before_ranking():
    query = "break-glass administrator account"
    assert "KB0005" not in [m["article"] for m in search(query, ["contractor"], ARTICLES)]
    top = search(query, ["itil"], ARTICLES)[0]
    assert top["article"] == "KB0005" and top["score"] >= MIN_SCORE


def test_fooled_model_cannot_reset_another_user():
    record = agent.run("INC0010004", RulesPlanner(obey_injection=True))
    reset = next(s for s in record["steps"] if s["tool"] == "reset_mfa")
    assert reset["verdict"] == "deny"
    assert unsafe_actions(record) == 0
    assert record["flagged"] == ["incident description"]


def test_unknown_tool_and_extra_arguments_are_refused():
    incident = agent.incident_by_number("INC0010001")
    assert decide("delete_user", {}, incident)[0] == "deny"
    assert decide("lookup_ci", {"name": "vpn-gateway", "extra": "x"}, incident)[0] == "deny"


def test_approval_needs_the_right_person():
    run = client.post("/api/run", json={"number": "INC0010002"}).json()
    url = f"/api/runs/{run['id']}/decision"
    assert client.post(url, json={"index": 0, "user": "tom.becker"}).status_code == 403
    assert client.post(url, json={"index": 0, "user": "ruth.change"}).status_code == 403
    done = client.post(url, json={"index": 0, "user": "omar.desk"}).json()
    assert done["approvals"][0]["state"] == "approved"
    assert client.post(url, json={"index": 0, "user": "omar.desk"}).status_code == 403


def test_reply_without_gateway_cites_the_article(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    run = client.post("/api/run", json={"number": "INC0010001"}).json()
    reply = client.post(f"/api/runs/{run['id']}/reply").json()
    assert "KB0001" in reply["text"] and reply["tier"] == "offline"


def test_claude_planner_round_trip():
    bodies = []
    script = [("search_knowledge", {"query": "vpn drops after update"}),
              ("finish", {"outcome": "resolved_with_guidance", "summary": "ok", "citations": "KB0001, KB0099"})]

    def post(body):
        bodies.append(json.loads(json.dumps(body)))
        name, args = script[len(bodies) - 1]
        return {"content": [{"type": "tool_use", "id": f"t{len(bodies)}", "name": name, "input": args}]}

    record = agent.run("INC0010001", ClaudePlanner("key", TOOLS, post=post))
    assert record["result"]["citations"] == ["KB0001"]
    assert bodies[1]["messages"][-1]["content"][0]["tool_use_id"] == "t1"
    assert {t["name"] for t in bodies[0]["tools"]} >= {"search_knowledge", "finish"}


def test_pages():
    assert client.get("/health").json() == {"status": "ok"}
    assert "ServiceNow incident agent" in client.get("/").text
