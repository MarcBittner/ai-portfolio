import json

import anyio
import duckdb
import pytest
from mcp.shared.memory import create_connected_server_and_client_session as connect

from loangate import db, tools

ARGS = {"change": "one_property", "county": "Ashby", "period": "2026-12"}


def call(requests):
    async def run():
        async with connect(tools.server) as session:
            listed = (await session.list_tools()).tools
            return listed, [await session.call_tool(name, args) for name, args in requests]

    return anyio.run(run)


def test_three_read_only_tools_each_with_an_output_schema():
    listed, _ = call([])
    assert sorted(t.name for t in listed) == ["list_measures", "query_measure", "rows_behind"]
    assert all(t.annotations.readOnlyHint and t.outputSchema for t in listed)


def test_no_name_or_address_in_any_answer(caplog):
    caplog.set_level("INFO", logger="loangate.tools")
    requests = [("list_measures", {"change": "today"}), ("rows_behind", ARGS),
                ("query_measure", {**ARGS, "measure": "late_share", "split": "none"})]
    _, results = call(requests)
    assert not any(r.isError for r in results)
    text = json.dumps([r.structuredContent for r in results])
    assert "Borrower" not in text and "Madeup Road" not in text
    assert len([r for r in caplog.records if r.name == "loangate.tools"]) == 3


def test_rows_are_capped_and_the_full_number_is_stated():
    _, [result] = call([("rows_behind", ARGS)])
    assert len(result.structuredContent["rows"]) == 50 < result.structuredContent["total_rows"]


def test_nothing_can_be_written_through_the_tools():
    _, results = call([("rows_behind", {**ARGS, "county": "x'; drop table property; --"}),
                       ("query_measure", {**ARGS, "measure": "delete", "split": "none"})])
    assert all(r.isError for r in results)
    with pytest.raises(duckdb.Error, match="read-only"):
        db.cursor().execute("delete from bank.main.property")
