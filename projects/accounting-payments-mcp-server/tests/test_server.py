import asyncio
import contextlib

import httpx
import pytest
from fastapi.testclient import TestClient
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from paymcp.api import create_app
from paymcp.pci import redact

PAN = "4111 1111 1111 1111"


@pytest.fixture()
def client():
    with TestClient(create_app()) as c:
        yield c


def rpc(client, method, params, role="collections"):
    headers = {"Accept": "application/json, text/event-stream"}
    if role:
        headers["Authorization"] = f"Bearer demo-{role}"
    res = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()["result"]


def call(client, name, args, role="collections"):
    return rpc(client, "tools/call", {"name": name, "arguments": args}, role)["structuredContent"]


def invoice(client, invoice_id):
    return next(i for i in client.get("/api/state").json()["invoices"] if i["id"] == invoice_id)


def test_each_role_sees_only_its_tools(client):
    def names(role):
        return {t["name"] for t in rpc(client, "tools/list", {}, role)["tools"]}

    assert "charge_saved_card" in names("collections")
    assert "refund_payment" not in names("collections")
    assert "charge_saved_card" not in names("support")
    assert "refund_payment" in names("controller")
    assert names(None) == set()


def test_hidden_tool_cannot_be_called(client):
    got = call(client, "refund_payment", {"payment_id": "PAY-900", "amount_cents": 100, "reason": "memo"})
    assert got["outcome"] == "denied"
    assert client.get("/api/state").json()["approvals"] == []


def test_missing_key_is_denied(client):
    assert call(client, "get_invoice", {"invoice_id": "INV-2041"}, role=None)["outcome"] == "denied"


@pytest.mark.parametrize("args", [{}, {"invoice_id": "2041"}, {"invoice_id": "INV-2041", "extra": 1}])
def test_arguments_are_checked_against_the_schema(client, args):
    assert call(client, "get_invoice", args)["outcome"] == "invalid"


@pytest.mark.parametrize("detail", [f"card {PAN}", "4111-1111-1111-1111", "4111111111111111"])
def test_card_number_is_blocked_and_never_stored(client, detail):
    got = call(client, "open_support_ticket", {"title": "phone payment", "detail": detail}, role="support")
    assert got["outcome"] == "blocked"
    state = client.get("/api/state")
    assert "4111" not in state.text
    assert state.json()["tickets"] == []


def test_agent_never_receives_the_card_token(client):
    got = call(client, "get_invoice", {"invoice_id": "INV-2041"})["result"]
    assert got["card_last4"] == "4242" and "card_token" not in got


def test_security_code_field_is_removed():
    safe, found = redact({"cvv": "123", "nested": [{"note": "ok"}]})
    assert found and safe["cvv"] == "[card data removed]"


def test_ordinary_numbers_are_not_flagged():
    assert redact({"order": "1234567890123", "amount_cents": 184250}) == ({"order": "1234567890123", "amount_cents": 184250}, False)


def test_charge_waits_for_a_person_and_runs_once(client):
    first = call(client, "charge_saved_card", {"invoice_id": "INV-2042"})
    again = call(client, "charge_saved_card", {"invoice_id": "INV-2042"})
    assert first["outcome"] == "approval_required"
    assert again["approval_id"] == first["approval_id"]
    assert invoice(client, "INV-2042")["status"] == "open"
    for _ in range(2):
        assert client.post(f"/api/approvals/{first['approval_id']}/approve").json()["status"] == "approved"
    assert invoice(client, "INV-2042")["erp_posting"] == "posted to Sage"
    assert call(client, "charge_saved_card", {"invoice_id": "INV-2042"})["outcome"] == "error"


def test_rejected_charge_moves_nothing(client):
    got = call(client, "charge_saved_card", {"invoice_id": "INV-2041"})
    client.post(f"/api/approvals/{got['approval_id']}/reject")
    assert invoice(client, "INV-2041")["status"] == "open"


def test_refund_cannot_exceed_the_payment(client):
    got = call(client, "refund_payment", {"payment_id": "PAY-900", "amount_cents": 99501, "reason": "too much"}, role="controller")
    assert got["outcome"] == "error"


def test_agents_have_no_way_to_approve(client):
    for role in ("collections", "support", "controller"):
        assert not [t for t in rpc(client, "tools/list", {}, role)["tools"] if "approv" in t["name"]]


def test_oversized_request_is_refused(client):
    res = client.post("/mcp", content=b"x" * 30_000, headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_reset_restores_the_data(client):
    got = call(client, "charge_saved_card", {"invoice_id": "INV-2041"})
    client.post(f"/api/approvals/{got['approval_id']}/approve")
    client.post("/api/reset")
    assert invoice(client, "INV-2041")["status"] == "open"
    assert client.get("/api/state").json()["audit"] == []


def test_official_mcp_client_can_use_the_server():
    app = create_app()

    async def run():
        async with contextlib.AsyncExitStack() as stack:
            await stack.enter_async_context(app.router.lifespan_context(app))
            http = await stack.enter_async_context(
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"Authorization": "Bearer demo-collections"}
                )
            )
            read, write, _ = await stack.enter_async_context(streamable_http_client("http://test/mcp", http_client=http))
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            tools = await session.list_tools()
            found = await session.call_tool("search_open_invoices", {"min_days_overdue": 30})
            doc = await session.read_resource("docs://card-data")
            prompt = await session.get_prompt("chase_overdue_invoice", {"invoice_id": "INV-2041"})
            return tools, found, doc, prompt

    tools, found, doc, prompt = asyncio.run(run())
    assert "charge_saved_card" in [t.name for t in tools.tools]
    assert [i["id"] for i in found.structuredContent["result"]["invoices"]] == ["INV-2043", "INV-2041"]
    assert "last four" in doc.contents[0].text
    assert "INV-2041" in prompt.messages[0].content.text
