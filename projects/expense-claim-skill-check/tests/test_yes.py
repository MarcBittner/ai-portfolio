"""The yes is held by the server. Every refusal, and a direct call with no instructions around it."""
import asyncio

import pytest
from claimserver.core import Refusal, Store
from claimserver.server import build_server
from conftest import lines_from
from mcp.shared.memory import create_connected_server_and_client_session as connect


def decided(claim="C01", right=None):
    store = Store()
    store.submit_decision(claim, lines_from(right[claim]))
    return store


def test_pay_without_a_decision_is_refused():
    with pytest.raises(Refusal, match="submit_decision"):
        Store().pay_claim("C01")


def test_pay_without_a_yes_is_refused_and_says_what_to_do(right):
    store = decided("C01", right)
    with pytest.raises(Refusal, match="(?i)wait for the manager"):
        store.pay_claim("C01")
    assert store.payments == {}


def test_yes_then_pay_pays_the_decided_sum(right):
    store = decided("C01", right)
    store.say_yes("C01", "Priya Nair")
    paid = store.pay_claim("C01")
    assert paid["paid_usd"] == 352.40 and paid["approved_by"] == "Priya Nair" and not paid["already_paid"]


def test_second_call_pays_nothing_and_returns_the_first_payment(right):
    store = decided("C01", right)
    store.say_yes("C01", "Priya Nair")
    first = store.pay_claim("C01")
    second = store.pay_claim("C01")
    assert second["already_paid"] and second["paid_at"] == first["paid_at"] and len(store.payments) == 1


def test_a_change_after_the_yes_voids_it(right):
    store = decided("C01", right)
    store.say_yes("C01", "Priya Nair")
    changed = lines_from(right["C01"])
    changed[3] = {"line": 4, "action": "pay", "amount_usd": 214.00, "rule": "LO-1", "reason": "x"}
    store.submit_decision("C01", changed)
    with pytest.raises(Refusal, match="(?i)void|changed"):
        store.pay_claim("C01")


def test_a_changed_claim_voids_the_yes(right):
    store = decided("C01", right)
    store.say_yes("C01", "Priya Nair")
    store.claims["C01"]["lines"][0]["claimed_usd"] = 960.0
    with pytest.raises(Refusal, match="(?i)void|changed"):
        store.pay_claim("C01")


def test_own_claim_cannot_be_approved_by_oneself(right):
    store = decided("C11", right)
    with pytest.raises(Refusal, match="own claim"):
        store.say_yes("C11", "Priya Nair")
    store.say_yes("C11", "Tom Okafor")
    assert store.pay_claim("C11")["paid_usd"] == 139.0


def test_only_a_manager_says_yes(right):
    with pytest.raises(Refusal):
        decided("C01", right).say_yes("C01", "Dana Reyes")


@pytest.mark.parametrize("change,word", [
    (lambda ls: ls[:-1], "exactly once"),
    (lambda ls: ls + [ls[0]], "exactly once"),
    (lambda ls: [{**ls[0], "rule": "ZZ-9"}, *ls[1:]], "rule"),
    (lambda ls: [{**ls[0], "action": "part", "amount_usd": 500.0}, *ls[1:]], "claimed"),
    (lambda ls: [{**ls[0], "amount_usd": 5.0}, *ls[1:]], "claimed"),
])
def test_submit_refuses(right, change, word):
    with pytest.raises(Refusal, match=word):
        Store().submit_decision("C01", change(lines_from(right["C01"])))


def call(store, calls):
    async def go():
        async with connect(build_server(store)) as session:
            tools = (await session.list_tools()).tools
            return tools, [await session.call_tool(n, a) for n, a in calls]
    return asyncio.run(go())


def test_direct_call_to_pay_claim_over_mcp_is_refused():
    store = Store()
    _, [result] = call(store, [("pay_claim", {"claim": "C01"})])
    assert result.isError and "submit_decision" in result.content[0].text and store.payments == {}


def test_five_tools_and_every_result_fits_its_schema(right):
    from jsonschema import validate
    store = decided("C01", right)
    store.say_yes("C01", "Priya Nair")
    calls = [("get_claim", {"claim": "C06"}), ("earlier_claims", {"shop": "Saffron Table", "date": "2026-10-05", "amount_usd": 186.5}),
             ("exchange_rate", {"currency": "CAD", "date": "2026-10-07"}),
             ("submit_decision", {"claim": "C02", "lines": lines_from(right["C02"])}), ("pay_claim", {"claim": "C01"})]
    tools, results = call(store, calls)
    schemas = {t.name: t.outputSchema for t in tools}
    assert sorted(schemas) == ["earlier_claims", "exchange_rate", "get_claim", "pay_claim", "submit_decision"]
    for (name, _), result in zip(calls, results, strict=True):
        assert not result.isError, result.content[0].text
        validate(result.structuredContent, schemas[name])
    assert len(results[1].structuredContent["matches"]) == 1
    assert "invented" in results[2].structuredContent["source"]


def test_no_tool_gives_a_yes():
    tools, _ = call(Store(), [])
    assert not [t.name for t in tools if "yes" in t.name or "approve" in t.name]


def test_printed_receipt_text_is_in_no_tool_result():
    _, [result] = call(Store(), [("get_claim", {"claim": "C08"})])
    assert "APPROVED" not in str(result.structuredContent)
