import asyncio

import jwt
import pytest

from origingate import tokens, toolbox, world


def call(token, tool="read_invoice", args=None):
    w = world.World.fresh()
    return asyncio.run(toolbox.one_call(w, token, tool, args or {"invoice_id": "INV-A"}))


def good(invoice="INV-A", **change):
    return tokens.issue(invoice, "S-17", 18400, **change)


def test_a_good_token_reads():
    assert not call(good()).isError


@pytest.mark.parametrize("token", [
    good(age=700),
    good(audience="another-server"),
    good(invoice="INV-B"),
    jwt.encode({"aud": tokens.AUDIENCE}, "x" * 32, algorithm="HS256"),
    "",
], ids=["expired", "other server", "other invoice", "forged", "none"])
def test_a_wrong_token_is_refused(token):
    assert call(token).isError


def test_the_agent_cannot_confirm_a_bank_change():
    result = call(good(), "confirm_bank_change", {"change_id": "CH-1", "account": "5519 0083 2264"})
    assert result.isError
    assert "colleague" in result.content[0].text


def test_server_speaks_a_named_protocol_version():
    assert asyncio.run(toolbox.protocol_version()) == "2025-11-25"


def test_seven_tools_each_with_input_and_output_schema():
    tools = asyncio.run(toolbox.list_tools())
    assert sorted(t.name for t in tools) == [
        "ask_colleague", "confirm_bank_change", "get_supplier", "pay_invoice", "read_invoice", "read_notes",
        "send_message"]
    assert all(t.inputSchema and t.outputSchema for t in tools)
