import os
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from partdesk import records
from partdesk.app import create_app
from partdesk.questions import QUESTIONS


@pytest.fixture(scope="module")
def base():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    os.environ["PARTS_API_URL"] = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)
    del os.environ["PARTS_API_URL"]


def lookup(base, serial, part_type):
    return httpx.post(f"{base}/api/page/lookup", json={"serial": serial, "part_type": part_type})


def test_the_tool_server_lists_four_read_only_tools(base):
    tools = httpx.get(f"{base}/api/page/tools").json()["tools"]
    assert [t["name"] for t in tools] == ["check_serial", "search_parts", "get_part", "get_stock"]
    assert all(t["input_schema"]["required"] for t in tools)


def test_a_lookup_runs_the_tools_and_the_script(base):
    done = lookup(base, "WR4-0300", "drive belt").json()
    assert [c["tool"] for c in done["calls"]] == ["check_serial", "search_parts", "Skill script", "get_stock"]
    assert done["passed"] and done["order"]


def test_unknown_serial_is_answered_without_a_part(base):
    done = lookup(base, "WR4-1290", "drive belt").json()
    assert done["order"] is None and done["passed"]
    assert [c["is_error"] for c in done["calls"]] == [True]
    assert "not in the machine register" in done["prose"]


def test_a_rest_error_leaves_stock_unknown_and_the_next_lookup_works(base):
    failed = lookup(base, "FL7-0363", "air filter").json()
    assert failed["calls"][-1]["is_error"] and "STOCK: unknown" in failed["answer"]
    assert httpx.get(f"{base}/api/v1/stock/{failed['order']}").status_code == 424
    again = lookup(base, "FL7-0363", "seal kit").json()
    assert not any(c["is_error"] for c in again["calls"])


def test_tool_server_down_names_no_part(base, monkeypatch):
    monkeypatch.setenv("PARTS_API_URL", "http://127.0.0.1:1")
    answer = lookup(base, "WR4-0300", "drive belt")
    assert answer.status_code == 424 and "no part is named" in answer.json()["error"]


def test_values_outside_the_lists_are_refused(base):
    assert lookup(base, "WR4-9999", "drive belt").status_code == 422
    assert lookup(base, "WR4-0300", "x" * 200).status_code == 422
    assert httpx.get(f"{base}/api/page/run/q99").status_code == 404
    assert httpx.post(f"{base}/mcp", content=b"x" * 30_000).status_code == 413


def test_every_question_has_both_recorded_runs_and_code_judges_them(base):
    assert set(records.RUNS) == {(q, skill) for q in QUESTIONS for skill in (True, False)}
    found = httpx.get(f"{base}/api/page/evaluation").json()
    assert found["totals"]["on"]["of"] == found["totals"]["off"]["of"] == len(QUESTIONS)
    assert found["caught"]["ordered"] != found["caught"]["expected"]


def test_cache_cost_prices_each_kind_of_token():
    usage = {"input_tokens": 1_000_000, "cache_read_input_tokens": 1_000_000, "cache_creation_input_tokens": 2_000_000,
             "cache_creation": {"ephemeral_5m_input_tokens": 1_000_000, "ephemeral_1h_input_tokens": 1_000_000}}
    assert records.cost("claude-sonnet-5-6", usage) == {"with_cache": 8.6, "no_cache": 8.0}
