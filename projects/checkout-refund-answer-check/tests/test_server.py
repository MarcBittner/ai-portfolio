import asyncio
import csv
from importlib import resources

import pytest
from mcp import Client

from refundcheck.orders import ORDERS, terms_of
from refundcheck.server import SUBJECTS, build_server, call

QUESTIONS = list(csv.DictReader(
    resources.files("refundcheck").joinpath("data/questions.tsv").read_text().splitlines(), delimiter="\t"))


def test_every_question_against_every_set_finds_no_clause_of_a_foreign_one():
    async def go():
        async with Client(build_server()) as client:
            for order_id in ORDERS:
                version = terms_of(ORDERS[order_id])
                found = await call(client, "find_clause", {"order_id": order_id, "subjects": list(SUBJECTS)})
                own = {c.number: c.text for c in version.clauses}
                assert {c["number"]: c["text"] for c in found["clauses"]} == own
            for q in QUESTIONS:
                for order_id in ("t1", "u1", "r1"):
                    version = terms_of(ORDERS[order_id])
                    found = await call(client, "find_clause", {"order_id": order_id, "subjects": list(SUBJECTS),
                                                               "question": q["question"]})
                    assert found["terms"] == version.label
                    assert all(c["text"] in {x.text for x in version.clauses} for c in found["clauses"])

    asyncio.run(go())


def test_every_tool_declares_an_output_schema():
    async def go():
        async with Client(build_server()) as client:
            tools = (await client.list_tools()).tools
            assert sorted(t.name for t in tools) == [
                "approved_sentences", "find_clause", "get_order", "hand_to_person"]
            assert all(t.output_schema for t in tools)

    asyncio.run(go())


def test_the_caller_refuses_a_result_that_does_not_fit_the_schema():
    async def go():
        async with Client(build_server()) as client:
            with pytest.raises(RuntimeError):
                await call(client, "get_order", {"order_id": "nobody"})

    asyncio.run(go())
