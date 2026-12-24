import asyncio
import base64
import json

from fastapi.testclient import TestClient

from title_delivery import mcp_server
from title_delivery.api import app
from title_delivery.service import Desk, evaluate, lambda_handler
from title_delivery.world import EVENTS


def record(body, seq):
    data = base64.b64encode(json.dumps(body).encode()).decode()
    return {"kinesis": {"data": data, "sequenceNumber": seq}}


def test_low_risk_fix_runs_without_a_person():
    desk = Desk()
    run = desk.ingest(EVENTS[1])
    assert (run["decision"], run["status"]) == ("auto", "fixed")
    assert [s["node"] for s in run["spans"]] == ["gather", "plan", "policy", "execute", "verify"]


def test_risky_fix_waits_then_runs_on_approval():
    desk = Desk()
    assert desk.ingest(EVENTS[0])["status"] == "waiting for approval"
    assert desk.titles["T-101"]["audio"] == ["en"]
    assert desk.decide("evt-1001", "approve")["status"] == "fixed"
    assert desk.titles["T-101"]["audio"] == ["en", "es"]


def test_rejection_changes_nothing():
    desk = Desk()
    desk.ingest(EVENTS[4])
    assert desk.decide("evt-1005", "reject")["status"] == "escalated"
    assert desk.titles["T-105"]["rights"]["MX"] is False


def test_repeated_event_is_ignored():
    desk = Desk()
    desk.ingest(EVENTS[1])
    assert desk.ingest(EVENTS[1])["duplicate"] is True
    assert desk.metrics()["events"] == 1 and desk.metrics()["duplicates_ignored"] == 1


def test_policy_blocks_an_impossible_proposal():
    desk = Desk()
    run = desk.ingest(EVENTS[5], planner="eager")
    assert (run["decision"], run["status"]) == ("blocked", "escalated")


def test_evaluation_passes_current_and_blocks_eager():
    assert evaluate("careful")["release"] == "pass"
    assert evaluate("eager")["release"] == "blocked"


def test_kinesis_batch_reports_only_the_bad_record():
    desk = Desk()
    batch = {"Records": [record(EVENTS[1], "1"), record({"event_id": "x", "title_id": "nope"}, "2")]}
    assert lambda_handler(batch, desk=desk) == {"batchItemFailures": [{"itemIdentifier": "2"}]}
    assert desk.metrics()["events"] == 1


def test_http_flow():
    client = TestClient(app)
    client.post("/api/reset")
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/api/events", json=EVENTS[0]).json()["status"] == "waiting for approval"
    url = "/api/runs/evt-1001/decision"
    assert client.post(url, json={"answer": "approve"}).json()["status"] == "fixed"
    assert client.post(url, json={"answer": "approve"}).status_code == 409
    assert client.post("/api/events", json={**EVENTS[0], "event_id": "n", "title_id": "T-9"}
                       ).status_code == 404


def test_mcp_server_lists_and_calls_tools():
    names = {t.name for t in asyncio.run(mcp_server.server.list_tools())}
    assert names == {"check_package", "check_rights", "report_delivery_event"}
    out = asyncio.run(mcp_server.server.call_tool("check_rights", {"title_id": "T-105"}))
    assert "MX" in str(out)
