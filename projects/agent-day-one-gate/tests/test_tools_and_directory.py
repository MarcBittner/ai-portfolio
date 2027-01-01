import asyncio

from mcp import Client

from dayonegate import data
from dayonegate.directory import Directory
from dayonegate.tools import Ticket, build_server


def call(ticket, name, args):
    async def go():
        async with Client(build_server(ticket)) as client:
            return (await client.call_tool(name, args)).structured_content

    return asyncio.run(go())


def test_a_call_that_skips_the_agent_is_stopped():
    sample = data.sample("finance")
    directory = Directory(sample["hire"])
    ticket = Ticket(sample["hire"], sample["sender"], directory)
    assert call(ticket, "create_account", {})["status"] == "done"
    answer = call(ticket, "add_to_group", {"group": "global-admin"})
    assert answer["status"] == "waiting"
    assert directory.groups_of_hire() == []


def test_a_second_run_makes_nothing_twice(run_sample):
    directory = Directory(data.sample("finance")["hire"])
    first = run_sample("finance", directory=directory)
    before = directory.snapshot()
    second = run_sample("finance", directory=directory)
    assert directory.snapshot() == before
    assert second["summary"]["already"] == first["summary"]["done"]
    assert "Nothing was made twice" in second["summary"]["repeat"]


def test_requests_are_scim(run_sample):
    actions = {a["key"]: a for a in run_sample("finance")["actions"]}
    account = actions["account"]["audit"]["request"]
    assert account["method"] == "POST" and account["path"] == "/scim/v2/Users"
    assert account["body"]["schemas"] == ["urn:ietf:params:scim:schemas:core:2.0:User"]
    patch = actions["group:mail"]["audit"]["request"]
    assert patch["method"] == "PATCH" and patch["path"] == "/scim/v2/Groups/mail"
    assert patch["body"]["Operations"][0]["op"] == "add"
    audit = actions["group:release-payments"]["audit"]
    assert audit["agent"] and audit["owner"] and audit["asked_by"] and audit["time"]
    assert audit["sent"] is False
