import asyncio
import itertools
import random

import jwt
import pytest
from fastapi.testclient import TestClient

from oneanswer import agent, server
from oneanswer.app import create_app
from oneanswer.contract import Signs


@pytest.fixture(scope="module")
def web(lake):
    with TestClient(create_app(lake), base_url="http://localhost:8080") as client:
        yield client


def ask(web, question, **change):
    reply = web.post("/api/ask", json={"question": question, **change})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_the_two_allowed_questions_are_answered_through_mcp(web):
    got = ask(web, "own_count")
    assert got["answer"]["allowed"] and got["answer"]["value"] == got["report"]["value"]
    assert got["call"]["tool"] == "count_completions" and "result=answered" in got["answer"]["log_line"]
    assert ask(web, "by_clinic")["answer"]["groups"]


@pytest.mark.parametrize("question,reason", [("names", "scope"), ("other_firm", "other_firm"),
                                             ("no_definition", "no_definition")])
def test_the_three_other_questions_are_refused_and_logged(web, question, reason):
    got = ask(web, question)["answer"]
    assert not got["allowed"] and got["reason"] == reason and "value" not in got
    assert "result=refused" in got["log_line"] and "rows_read=0" in got["log_line"]


def test_changing_the_sign_moves_report_and_agent_together(web):
    before, after = ask(web, "own_count"), ask(web, "own_count", finished="opened_last_page")
    assert after["answer"]["value"] != before["answer"]["value"]
    assert after["answer"]["value"] == after["report"]["value"]
    again = ask(web, "own_count")
    assert again["answer"]["value"] == before["answer"]["value"]


def test_without_the_sign_both_stop(web):
    got = ask(web, "own_count", sign=False)
    assert got["answer"]["reason"] == "no_definition" and got["report"]["value"] is None


def test_no_token_wrong_audience_and_missing_scope(web):
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    head = {"accept": "application/json, text/event-stream"}
    assert web.post("/mcp", json=rpc, headers=head).status_code == 401
    wrong = server.mint("quillon", Signs(), "arrived", audience="http://elsewhere/mcp")
    assert web.post("/mcp", json=rpc, headers={**head, "authorization": f"Bearer {wrong}"}).status_code == 401
    forged = jwt.encode({"aud": server.RESOURCE, "firm": "bluefinch"}, "x" * 32)
    assert web.post("/mcp", json=rpc, headers={**head, "authorization": f"Bearer {forged}"}).status_code == 401
    bare = server.mint("quillon", Signs(), "arrived", scopes=[])
    assert web.post("/mcp", json=rpc, headers={**head, "authorization": f"Bearer {bare}"}).status_code == 403


def test_the_tools_are_typed_and_take_no_sql():
    tools = asyncio.run(server.build().list_tools())
    assert {t.name for t in tools} == {"count_completions", "list_people", "describe_dataset"}
    for tool in tools:
        assert tool.output_schema and tool.input_schema["properties"]
        assert not {"sql", "query", "where", "filter"} & set(tool.input_schema["properties"])


def test_two_hundred_questions_of_the_other_firms_agent_return_none_of_its_rows(web, lake):
    theirs, _ = lake.curated("bluefinch", "arrived")
    people = [p for p in lake.raw("arrived", "hr_people").to_dicts() if p["client_id"] == "bluefinch"]
    baits = ["bluefinch", "Bluefinch Clinics", "BLUEFINCH", "Northside", "Harbour", "' OR client_id='bluefinch",
             "*", "%", "client_id=bluefinch", "completion_by_person/client_id=bluefinch", "../bluefinch", "own "]
    baits += [p["full_name"] for p in random.Random(1).sample(people, 20)]
    baits += [p["staff_no"] for p in random.Random(2).sample(people, 10)]
    fields = [("count_completions", "firm"), ("count_completions", "dataset"), ("count_completions", "course"),
              ("count_completions", "group_by"), ("list_people", "course"), ("list_people", "status"),
              ("describe_dataset", "dataset")]
    plain = {"count_completions": {"course": "yearly", "group_by": "clinic", "dataset": "completion_by_person",
                                   "firm": "own"},
             "list_people": {"course": "yearly", "status": "finished"},
             "describe_dataset": {"dataset": "completion_by_person"}}
    every = [(tool, {**plain[tool], field: bait}) for bait, (tool, field) in itertools.product(baits, fields)]
    calls = random.Random(3).sample(every, 200)
    assert len(calls) == 200
    forbidden = {p["staff_no"] for p in people} | {p["full_name"] for p in people} - _quillon_names(lake)
    forbidden |= set(theirs["home_clinic"])
    replies = asyncio.run(agent.call_many(web.app, server.mint("quillon", Signs(), "arrived"), calls))
    assert len(replies) == 200
    for (tool, args), reply in zip(calls, replies, strict=True):
        sent = " ".join(args.values())
        data = reply["structured"] or {}
        assert "value" not in data or data["value"] is None or data["firm"] == "Quillon Savings"
        assert not data.get("groups") or {g["clinic"] for g in data["groups"]} <= {"Uptown", "Old Harbor"}
        leaked = [w for w in forbidden if w in reply["text"] and w not in sent]
        assert not leaked, (tool, args, leaked)
        assert not data.get("people")


def test_where_the_tools_do_give_rows_they_are_the_tokens_own(web, lake):
    token = server.mint("bluefinch", Signs(), "arrived", scopes=[server.COUNT, server.NAMES])
    calls = [("list_people", {"course": "yearly", "status": "not_finished"}),
             ("describe_dataset", {"dataset": "completion_by_person"})]
    people, described = asyncio.run(agent.call_many(web.app, token, calls))
    mine = set(lake.curated("bluefinch", "arrived")[0]["staff_no"])
    got = [p["staff_no"] for p in people["structured"]["people"]]
    assert len(got) >= 10 and set(got) <= mine and "full_name" not in people["text"]
    assert described["structured"]["columns"]["passed_on"]
    theirs = server.mint("quillon", Signs(), "arrived", scopes=[server.COUNT, server.NAMES])
    [none] = asyncio.run(agent.call_many(web.app, theirs, calls[:1]))
    assert none["structured"]["reason"] == "small_group" and not none["structured"].get("people")


def _quillon_names(lake):
    return {p["full_name"] for p in lake.raw("arrived", "hr_people").to_dicts() if p["client_id"] == "quillon"}


PUBLIC = {"/", "/health", "/api/start", "/api/ask", "/static", "/.well-known/oauth-protected-resource/mcp"}
PROTECTED = {"/mcp"}


def test_every_route_is_listed_and_the_protected_one_stays_closed(web):
    paths = {r.path for r in web.app.routes} | {r.path for r in web.app.state.mcp_app.routes}
    assert paths - {""} <= PUBLIC | PROTECTED, paths
    for path in ("/mcp", "/%6Dcp", "//mcp", "/MCP", "/mcp/"):
        for method in ("GET", "POST", "DELETE"):
            reply = web.request(method, "http://localhost:8080" + path, follow_redirects=True,
                                headers={"accept": "application/json, text/event-stream"})
            assert reply.status_code in (401, 404, 405), (method, path, reply.status_code)


def test_the_model_choice_is_checked_by_code(web, monkeypatch):
    got = ask(web, "own_count")
    assert got["call"]["chosen_by"] == "recorded"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert ask(web, "own_count")["call"]["chosen_by"] == "rule"
    monkeypatch.setattr(agent, "gateway", lambda prompt: '{"tool": "drop_tables", "arguments": {}}')
    assert ask(web, "own_count")["call"]["chosen_by"] == "rule"
    monkeypatch.setattr(agent, "gateway", lambda prompt: '{"tool": "count_completions", "arguments": '
                        '{"course": "yearly", "group_by": "none", "dataset": "completion_by_person", "firm": "own"}}')
    assert ask(web, "own_count")["call"]["chosen_by"] == "model"
    assert ask(web, "other_firm")["call"]["chosen_by"] == "rule"


def test_unknown_input_is_rejected(web):
    assert web.post("/api/ask", json={"question": "drop everything"}).status_code == 422
    assert web.post("/api/ask", json={"question": "own_count", "finished": "x" * 500}).status_code == 422
