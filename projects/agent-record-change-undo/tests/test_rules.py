import asyncio
import threading

import pytest
from mcp import Client

from recordgate.agents import build_server, new_visitor
from recordgate.store import Refused


@pytest.fixture
def visitor():
    return asyncio.run(new_visitor())


def pick(visitor, company, field, after=None):
    return next(p for p in visitor.proposals if p.company == company and p.field == field and after in (None, p.after))


def quillfen_industry(v):
    return pick(v, "Quillfen Freight", "industry")


def quillfen_mailing(v):
    return pick(v, "Quillfen Freight", "mailing")


def tollbeck(v):
    return pick(v, "Tollbeck Packaging", "status")


def marrowick_mailing(v):
    return pick(v, "Marrowick Cold Chain", "mailing")


def owner(v, after):
    return pick(v, "Marrowick Cold Chain", "owner", after)


def codes(visitor, proposal):
    return [code for code, _ in visitor.blockers(proposal)]


def test_six_changes_wait_and_come_through_the_agents(visitor):
    assert len(visitor.proposals) == 6
    assert [p.agent for p in visitor.proposals].count("cleanup") == 3


def test_changes_that_need_payments_wait_until_the_import_has_run(visitor):
    assert codes(visitor, tollbeck(visitor)) == ["waits_import"]
    with pytest.raises(Refused):
        visitor.approve(tollbeck(visitor).id)
    assert codes(visitor, quillfen_industry(visitor)) == []
    visitor.run_import()
    assert codes(visitor, marrowick_mailing(visitor)) == []
    assert codes(visitor, tollbeck(visitor)) == ["no_longer_holds"]
    with pytest.raises(Refused):
        visitor.approve(tollbeck(visitor).id)
    assert visitor.records["Tollbeck Packaging"]["status"] == "active"


def test_editing_the_definition_moves_both_agents_and_marks_what_no_longer_holds(visitor):
    visitor.run_import()
    before = visitor.customer_count()
    assert codes(visitor, marrowick_mailing(visitor)) == []
    visitor.set_months(6)
    assert visitor.customer_count() < before
    assert "no_longer_holds" in codes(visitor, marrowick_mailing(visitor))

    async def ask(agent):
        async with Client(build_server(visitor, agent)) as client:
            return (await client.call_tool("count_customers", {})).structured_content

    assert asyncio.run(ask("cleanup")) == asyncio.run(ask("campaign"))
    assert asyncio.run(ask("cleanup"))["customers"] == visitor.customer_count()
    with pytest.raises(Refused):
        visitor.set_months(7)


def test_two_people_saying_yes_at_once_changes_the_record_once(visitor):
    change = quillfen_industry(visitor)
    barrier, results = threading.Barrier(8), []

    def say_yes():
        barrier.wait()
        try:
            visitor.approve(change.id)
            results.append("done")
        except Refused:
            results.append("already")

    threads = [threading.Thread(target=say_yes) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count("done") == 1
    assert len([line for line in visitor.log if line["kind"] == "yes"]) == 1


def test_no_changes_nothing_and_the_agent_is_told_why(visitor):
    change = quillfen_industry(visitor)
    records = visitor.snapshot()
    visitor.refuse(change.id, "source")
    assert visitor.snapshot() == records
    told = visitor.decisions("cleanup")
    assert told[-1]["decision"] == "no" and "source" in told[-1]["reason"].lower()
    assert visitor.decisions("campaign") == []


def test_undo_shows_what_was_built_on_it_first(visitor):
    visitor.run_import()
    first = quillfen_industry(visitor)
    visitor.approve(first.id)
    visitor.approve(quillfen_mailing(visitor).id)
    preview = visitor.undo_preview(first.id)
    assert [d["company"] for d in preview["built_on"]] == ["Quillfen Freight"]
    assert visitor.records["Quillfen Freight"]["industry"] == "Logistics"
    visitor.undo(first.id, [], preview["version"])
    assert visitor.records["Quillfen Freight"] ["mailing"] == "yes"
    assert visitor.broken_reasons(quillfen_mailing(visitor))


def test_undo_asks_about_a_later_change_to_the_same_field(visitor):
    visitor.run_import()
    older = owner(visitor, "North team")
    visitor.approve(older.id)
    visitor.approve(marrowick_mailing(visitor).id)
    visitor.approve(owner(visitor, "Mailing follow-up team").id)
    preview = visitor.undo_preview(older.id)
    assert preview["later"] and preview["stays"] == "Mailing follow-up team"
    visitor.undo(older.id, [], preview["version"])
    assert visitor.records["Marrowick Cold Chain"]["owner"] == "Mailing follow-up team"


def test_an_old_preview_cannot_be_used(visitor):
    first = quillfen_industry(visitor)
    visitor.approve(first.id)
    preview = visitor.undo_preview(first.id)
    visitor.approve(owner(visitor, "North team").id)
    with pytest.raises(Refused):
        visitor.undo(first.id, [], preview["version"])


def test_the_agents_have_no_tool_that_writes(visitor):
    async def run():
        async with Client(build_server(visitor, "cleanup")) as client:
            tools = (await client.list_tools()).tools
            records, log = visitor.snapshot(), list(visitor.log)
            args = {"read_company": {"company": "Quillfen Freight"}}
            for tool in tools:
                if tool.name != "propose_change":
                    assert tool.annotations.read_only_hint, tool.name
                    assert not (await client.call_tool(tool.name, args.get(tool.name, {}))).is_error
            wish = {"company": "Lanternby Print", "field": "status", "before": "active", "after": "inactive",
                    "why": "test", "source": "payments", "rests_on": []}
            assert not (await client.call_tool("propose_change", wish)).is_error
            assert (visitor.snapshot(), visitor.log) == (records, log)
            bad = await client.call_tool("propose_change", {**wish, "field": "employees"})
            assert bad.is_error
            return sorted(tool.name for tool in tools)

    assert asyncio.run(run()) == [
        "count_customers", "customer_definition", "list_companies", "my_decisions",
        "payments_status", "propose_change", "read_company", "waiting_changes",
    ]
