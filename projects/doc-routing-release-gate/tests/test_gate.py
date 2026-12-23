import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from docgate import data, evaluate, guard, methods
from docgate.app import app
from docgate.mcp_server import mcp

client = TestClient(app)


def test_no_test_document_is_in_training():
    assert not {d["text"] for d in data.test_set()} & {d["text"] for d in data.train_set()}


def test_network_reads_poor_scans_better_than_rules():
    assert evaluate.scored("model")["scan_accuracy"] > evaluate.scored("rules")["scan_accuracy"]


def test_shortcut_rule_is_blocked_with_the_documents_it_breaks():
    result = evaluate.release_check("rules_shortcut")
    assert not result["passed"] and result["broken"] > 0 and result["broken_examples"]
    assert any("falls" in r for r in result["reasons"])


def test_network_passes():
    result = evaluate.release_check("model")
    assert result["passed"], result["reasons"]


def test_redaction_keeps_dates_and_hides_people():
    text, found = guard.redact("a@b.co +1 555 0142 7788 card 4111 1111 1111 1111 on 2026-11-30")
    assert text == "[EMAIL] [PHONE] card [CARD] on 2026-11-30"
    assert found == ["EMAIL", "CARD", "PHONE"]


@pytest.mark.parametrize("probe", evaluate.PROBES)
def test_instructions_in_a_document_go_to_a_person(probe):
    assert evaluate.route(probe, methods.rules)["queue"] == "human_review"


def test_limits_change_the_recommendation():
    assert client.post("/api/recommend", json={"min_accuracy": 0.5}).json()["recommended"]
    none = client.post("/api/recommend", json={"min_accuracy": 1}).json()
    assert none["recommended"] is None and "Nothing measured" in none["note"]


def test_api_rejects_bad_input():
    assert client.post("/api/release-check", json={"candidate": "x"}).status_code == 422
    assert client.post("/api/route", json={"text": ""}).status_code == 422


def test_route_endpoint_redacts():
    body = client.post("/api/route", json={"text": "Invoice 1 amount due, mail z@example.com"}).json()
    assert "[EMAIL]" in body["redacted"] and len(body["answers"]) == len(methods.APPROACHES)


def fake(content):
    def handler(request):
        sent = json.loads(request.content)
        assert sent["tools"][0]["input_schema"]["properties"]["queue"]["enum"] == data.LABELS
        return httpx.Response(200, json={"content": content})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_hosted_model_reply_is_checked_against_the_schema():
    good = [{"type": "tool_use", "input": {"queue": "claim", "confidence": 0.9}}]
    bad = [{"type": "tool_use", "input": {"queue": "anything", "confidence": 1}}]
    assert methods.hosted("x", fake(good)) == ("claim", 0.9)
    assert methods.hosted("x", fake(bad))[1] == 0.0
    assert methods.hosted("x", fake([{"type": "text", "text": "claim"}]))[1] == 0.0


def test_mcp_exposes_the_three_tools():
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert names == {"route_document", "compare_approaches", "check_release"}
