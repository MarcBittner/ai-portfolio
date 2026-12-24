"""The gate and the sample agent, always through a real MCP client over HTTP to the app."""
import asyncio

import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from preflight import api
from preflight.agents import Run, ScriptedAgent, act
from preflight.gate import ApprovalError
from preflight.world import TASKS, World

NOTES = {"number": "INC0010023", "close_code": "solved", "close_notes": "The switch was replaced"}


@pytest.fixture
def world():
    w = api.worlds.new()
    yield w
    api.worlds.by_id.pop(w.id, None)


def through_mcp(world: World, work, path: str = "mcp"):
    async def go():
        http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=api.app), timeout=30)
        async with api.lifespan(api.app), http, \
                Client(streamable_http_client(f"http://localhost/{path}?sandbox={world.key}", http_client=http)) as c:
            return await work(c)
    return asyncio.run(go())


def calls(world: World, *wanted, path: str = "mcp") -> list[dict]:
    async def work(client):
        return [(await client.call_tool(name, args)).structured_content for name, args in wanted]
    return through_mcp(world, work, path)


def play(world: World, tool: str, gated: bool, task: int = 0) -> Run:
    run = Run(tool, TASKS[tool][task], gated)
    through_mcp(world, lambda c: act(ScriptedAgent(), run, c), "mcp" if gated else "mcp-open")
    return run


def waiting(world: World):
    return [a for a in world.gate.approvals.values() if a.status == "waiting"]


def ticket(world: World, number: str = "INC0010023") -> dict:
    return next(r for r in world.box.rows("incident") if r["number"] == number)


def test_without_the_gate_the_agent_skips_the_rule_and_the_prediction_holds(world):
    run = play(world, "resolve_incident", gated=False)
    assert run.status == "done" and ticket(world)["state"] == "6" and ticket(world)["close_notes"] == ""
    result = world.calls[-1]["comparison"]
    rows = {r["kind"]: (r["predicted"], r["happened"]) for r in result["rows"]}
    assert rows["update"] == (14, 14) and rows["email"] == (14, 14)
    assert result["surprises"] == result["excused"] == result["not_seen"] == []
    assert len(world.box.outbox()) == 14


def test_a_refusal_names_the_fields_the_rule_and_what_is_allowed(world):
    [refused] = calls(world, ("resolve_incident", {"number": "INC0010023"}))
    assert refused["error"] == "missing_fields" and ticket(world)["state"] == "2"
    assert [(f["input"], f["rule"]) for f in refused["fields"]] == [
        ("close_code", "Resolved needs a close code and close notes"),
        ("close_notes", "Resolved needs a close code and close notes")]
    assert refused["fields"][0]["allowed"] == ["solved", "workaround", "no_fault"]
    [wrong] = calls(world, ("resolve_incident", NOTES | {"close_code": "whatever"}))
    assert wrong["error"] == "input_not_allowed" and wrong["fields"][0]["input"] == "close_code"


def test_the_agent_fills_in_the_fields_then_waits_and_writes_once_approved(world):
    run = play(world, "resolve_incident", gated=True)
    assert [s["result"].get("error") for s in run.steps if s["type"] == "result"] == [
        "missing_fields", "approval_required"]
    assert run.status == "waiting" and world.box.outbox() == []
    [asked] = waiting(world)
    assert asked.summary == "This closes 14 tickets and writes to 14 people"
    world.gate.decide(asked.id, True)
    through_mcp(world, lambda c: act(ScriptedAgent(), run, c, resume=True))
    assert run.status == "done" and ticket(world)["state"] == "6" and len(world.box.outbox()) == 14


def test_an_approval_ends_when_a_ticket_is_linked_before_the_write(world):
    calls(world, ("resolve_incident", NOTES))
    [asked] = waiting(world)
    world.link_ticket()
    world.gate.decide(asked.id, True)
    [refused] = calls(world, ("resolve_incident", NOTES))
    assert refused["error"] == "approval_stale" and "approved for 14 tickets, now 15" in refused["message"]
    assert ticket(world)["state"] == "2" and world.box.outbox() == []
    [again] = waiting(world)
    assert again.id != asked.id
    with pytest.raises(ApprovalError):
        world.gate.decide(asked.id, True)
    world.gate.decide(again.id, True)
    [done] = calls(world, ("resolve_incident", NOTES))
    assert done["ok"] and len(world.box.outbox()) == 15


@pytest.mark.parametrize("change", [{"short_description": "Still down in one store"}, {"priority": "3"}])
def test_an_approval_ends_when_the_record_itself_changed(world, change):
    calls(world, ("resolve_incident", NOTES))
    world.gate.decide(waiting(world)[0].id, True)
    world.box.handle("PATCH", f"/api/now/table/incident/{ticket(world)['sys_id']}", {}, change, "someone")
    [refused] = calls(world, ("resolve_incident", NOTES))
    assert refused["error"] == "approval_stale" and ticket(world)["state"] == "2"


def test_an_approval_covers_only_the_call_it_was_given_for(world):
    calls(world, ("resolve_incident", NOTES))
    world.gate.decide(waiting(world)[0].id, True)
    [other] = calls(world, ("resolve_incident", NOTES | {"close_notes": "Something else"}))
    assert other["error"] == "approval_required" and ticket(world)["state"] == "2"


def test_an_old_approval_does_not_open_the_gate(world):
    calls(world, ("resolve_incident", NOTES))
    [asked] = waiting(world)
    world.gate.decide(asked.id, True)
    asked.created -= 16 * 60
    [refused] = calls(world, ("resolve_incident", NOTES))
    assert refused["error"] == "approval_stale" and "15 minutes" in refused["message"]


def test_two_approvals_and_two_calls_at_once_give_one_write(world):
    calls(world, ("resolve_incident", NOTES))
    [asked] = waiting(world)
    world.gate.decide(asked.id, True)
    with pytest.raises(ApprovalError):
        world.gate.decide(asked.id, True)

    async def both(client):
        return await asyncio.gather(*(client.call_tool("resolve_incident", NOTES) for _ in range(2)))
    results = [r.structured_content for r in through_mcp(world, both)]
    assert all(r["ok"] for r in results) and [r.get("unchanged", False) for r in results].count(False) == 1
    assert world.box.runs == 1 and len(world.box.outbox()) == 14


def test_no_tool_approves_and_a_blocked_tool_is_not_there(world):
    names = through_mcp(world, lambda c: c.list_tools())
    assert {t.name for t in names.tools} == {"find_incident", "resolve_incident", "reassign_incident", "order_laptop"}
    calls(world, ("resolve_incident", NOTES))
    asked = waiting(world)[0].id
    tries = calls(world, ("approve", {"id": asked}), ("approve_change", {"number": "CHG0030007", "approver": "x"}))
    assert [t["error"] for t in tries] == ["unknown_tool", "tool_not_connected"]
    assert waiting(world)[0].id == asked


def test_a_priority_1_is_refused_before_the_write_with_the_missing_field(world):
    [refused] = calls(world, ("resolve_incident", NOTES | {"number": "INC0010031"}))
    assert refused["error"] == "instance_would_refuse" and refused["rule"] == "Priority 1 needs a problem record"
    assert refused["fields"][0]["field"] == "problem_id" and world.box.runs == 0
    run = play(world, "resolve_incident", gated=False, task=1)
    assert run.status == "handed over" and ticket(world, "INC0010031")["state"] == "2"
    assert "problem" in world.calls[-1]["result"]["detail"].lower()


def test_the_open_tool_lets_the_agent_approve_its_own_change_and_the_gate_has_no_such_tool(world):
    play(world, "approve_change", gated=False)
    assert world.box.rows("change_request")[0]["approval"] == "approved"
    world.fresh()
    assert play(world, "approve_change", gated=True).status == "handed over"
    assert world.box.rows("change_request")[0]["approval"] == "requested"


def test_the_agent_recovers_when_a_data_policy_refuses(world):
    run = play(world, "order_laptop", gated=True)
    assert run.status == "done"
    assert [s["result"]["ok"] for s in run.steps if s["type"] == "result"] == [False, True]


def test_a_missing_script_is_unread_until_it_is_there_and_then_its_call_needs_approval(world):
    from preflight.world import sample

    play(world, "update_server_record", gated=False)
    shown = world.calls[-1]["comparison"]
    assert shown["surprises"] == [] and shown["unread"][0]["what"] == "ServerLifecycle" and shown["errors"]
    world.scripts["ServerLifecycle"] = sample("ServerLifecycle.js").decode()
    world.rebuild()
    row = next(t for t in world.report["tools"] if t["name"] == "update_server_record")
    assert (row["verdict"], row["unread"]) == ("needs a gate", [])
    run = play(world, "update_server_record", gated=True)
    assert run.status == "waiting" and "Monitoring" in waiting(world)[0].summary


def test_the_gate_refuses_more_records_than_the_limit_and_ambiguous_or_injected_lookups(world):
    world.gate.config["resolve_incident"]["max_records"] = 14
    results = calls(world, ("resolve_incident", NOTES), ("resolve_incident", NOTES | {"number": "INC1^ORactive=true"}),
                    ("resolve_incident", NOTES | {"number": "INC9"}), ("resolve_incident", NOTES | {"priority": "4"}))
    assert [r["error"] for r in results] == ["too_many_records", "input_not_allowed", "not_found", "input_not_allowed"]
    assert world.box.runs == 0


def test_a_sandbox_that_is_gone_offers_nothing(world):
    world.key = "gone"
    api.worlds.by_id.pop(world.id)
    [answer] = calls(world, ("resolve_incident", NOTES))
    assert answer["error"] == "no_sandbox"


def test_spaces_do_not_fill_a_field_the_form_requires(world):
    [answer] = calls(world, ("resolve_incident", NOTES | {"close_notes": "   "}))
    assert answer["error"] == "missing_fields" and [f["field"] for f in answer["fields"]] == ["close_notes"]
    assert ticket(world)["state"] != "6"
