import asyncio
import socket
import subprocess
import sys
import threading
import time

import pytest
import uvicorn
from fastapi.testclient import TestClient

from purchasing import agent, evals, pipeline, semantic
from purchasing.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def warehouse(client):
    from purchasing.app import warehouse
    return warehouse()


def test_first_load_publishes(client):
    load = client.get("/api/overview").json()["load"]
    assert load["published"] and all(c["passed"] for c in load["checks"])


@pytest.mark.parametrize("feed,failing", [
    ("cents", "prices_match_the_catalog"), ("missing_invoices", "invoices_cover_recent_orders"),
    ("double_orders", "unique_stg_orders_po_id"), ("renamed_category", "accepted_values_stg_catalog_category"),
    ("stale_support", "feeds_are_fresh"),
])
def test_a_broken_feed_is_held_and_numbers_do_not_move(client, feed, failing):
    before = client.get("/api/metric?metric=savings&split=supplier").json()["rows"]
    load = client.post("/api/load", json={"feed": feed}).json()
    assert not load["published"]
    assert failing in [c["test"] for c in load["checks"] if not c["passed"]]
    assert client.get("/api/metric?metric=savings&split=supplier").json()["rows"] == before


def test_dbt_itself_passes_on_the_loaded_warehouse(warehouse):
    warehouse.run("normal")
    warehouse.con.close()
    try:
        subprocess.run([sys.executable, "-m", "dbt.cli.main", "build", "--project-dir", str(pipeline.DBT_DIR),
                        "--profiles-dir", str(pipeline.DBT_DIR)], check=True)
    finally:
        from purchasing.app import state
        state["warehouse"] = pipeline.Warehouse()


def test_accuracy_set_passes_on_word_matching(client):
    found = client.post("/api/evals").json()
    assert found["passed"] == found["total"], [c for c in found["cases"] if not c["passed"]]


def test_accuracy_set_catches_a_wrong_definition(client, monkeypatch):
    monkeypatch.setitem(semantic.METRICS["spend"], "sql", "round(sum(list_value), 2)")
    found = client.post("/api/evals").json()
    assert "the total does not match the raw rows" in [c["problem"] for c in found["cases"]]


def test_every_metric_runs_on_every_split(client):
    for metric in semantic.METRICS:
        for split in semantic.SPLITS:
            assert client.get(f"/api/metric?metric={metric}&split={split}&weeks=13").json()["rows"]


def test_role_limits_hold_on_every_route(client):
    assert client.get("/api/metric?metric=spend&role=support").status_code == 403
    rows = client.get("/api/metric?metric=spend&role=lab_aster&split=lab").json()["rows"]
    assert [name for name, _ in rows] == ["Aster Therapeutics"]
    found = client.post("/api/ask", json={"question": "Why are orders late?", "role": "lab_aster"}).json()
    assert {t["lab"] for t in found["search"]["tickets"]} == {"Aster Therapeutics"}


def test_a_model_choice_is_checked_against_the_schema(warehouse):
    question = "Where does the money go?"
    good = agent.ask(warehouse, "ops", question, model=lambda q, v: (
        {"tool": "query_metric", "metric": "spend", "split": "supplier", "weeks": 4}, "stub"))
    assert good["status"] == "answered" and good["result"]["split"] == "supplier"
    bad = agent.ask(warehouse, "ops", question, model=lambda q, v: (
        {"tool": "query_metric", "metric": "drop table", "split": "supplier", "weeks": 4}, "stub"))
    assert bad["status"] == "refused"
    down = agent.ask(warehouse, "ops", question, model=lambda q, v: 1 / 0)
    assert down["status"] == "refused" and "did not answer" in down["read_by"]


def test_undefined_terms_never_reach_the_model(warehouse):
    answer = agent.ask(warehouse, "ops", "What is our cash runway?", model=lambda q, v: pytest.fail("called"))
    assert answer["status"] == "refused"


def test_mcp_needs_a_token(client):
    assert client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 401


def test_a_real_mcp_client_reads_governed_numbers():
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        time.sleep(0.05)

    async def session(token):
        headers = {"authorization": f"Bearer {token}"}
        url = f"http://127.0.0.1:{port}/mcp"
        async with streamablehttp_client(url, headers=headers) as (read, write, _), ClientSession(read, write) as client:
            await client.initialize()
            tools = [t.name for t in (await client.list_tools()).tools]
            return tools, await client.call_tool("query_metric", {"metric": "spend", "split": "supplier"})

    try:
        tools, found = asyncio.run(session("demo-operations"))
        assert tools == ["list_metrics", "query_metric", "search_tickets"] and not found.isError
        _, denied = asyncio.run(session("demo-support"))
        assert denied.isError and "cannot see spend" in denied.content[0].text
    finally:
        server.should_exit = True
        thread.join()


def test_cases_cover_all_outcomes():
    kinds = {c[2] if isinstance(c[2], str) else "number" for c in evals.CASES}
    assert kinds == {"number", "search_tickets", "refused", "denied"}
