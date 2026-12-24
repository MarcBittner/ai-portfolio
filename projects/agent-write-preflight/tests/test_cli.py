"""The command in a pipeline, and the gate in front of an instance on the reader's own machine."""
import argparse
import asyncio
import json
import threading

import httpx
import httpx2
import pytest
from helpers import SAMPLE
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from preflight.cli import build_gate, gate_app, instance_from, main
from preflight.instance import Instance
from preflight.rules import load
from preflight.sandbox import AGENT, Sandbox
from preflight.world import RECORDS

US, TOOLS = str(SAMPLE / "update-set.xml"), str(SAMPLE / "tools.json")
BASE = ["check", "--update-set", US, "--tools", TOOLS, "--account-roles", "itil"]
NOTES = {"number": "INC0010023", "close_code": "solved", "close_notes": "The switch was replaced"}


def test_the_pipeline_fails_on_a_skipped_rule_and_passes_on_the_repaired_tools(tmp_path, capsys):
    assert main([*BASE, "--fail-on", "skipped-rule", "--out", str(tmp_path)]) == 1
    assert "resolve_incident fails on skipped-rule" in capsys.readouterr().err
    repaired = [*BASE[:4], str(tmp_path / "tools.json"), "--fail-on", "skipped-rule"]
    assert main(repaired) == 0


def test_unread_code_fails_until_the_script_is_given(capsys):
    assert main([*BASE, "--fail-on", "unread"]) == 1
    assert "ServerLifecycle" in capsys.readouterr().out
    assert main([*BASE, "--fail-on", "unread", "--script", f"ServerLifecycle={SAMPLE / 'ServerLifecycle.js'}"]) == 0


def test_a_file_that_cannot_be_read_is_its_own_exit_code(tmp_path, capsys):
    (tmp_path / "bad.xml").write_text("nothing")
    assert main(["check", "--update-set", str(tmp_path / "bad.xml"), "--tools", TOOLS]) == 2
    assert main(["check", "--update-set", str(tmp_path / "none.xml"), "--tools", TOOLS]) == 2
    assert capsys.readouterr().err.count("preflight:") == 2


@pytest.fixture
def box():
    return Sandbox(load((SAMPLE / "update-set.xml").read_bytes()), RECORDS, ["itil"])


def gate_args(folder, update_set=US):
    main([*BASE, "--out", str(folder)])
    return argparse.Namespace(update_set=SAMPLE / "update-set.xml" if update_set == US else update_set, script=[],
                              tools=folder / "tools.json", gate=folder / "gate.json", account_id=AGENT)


def test_the_gate_files_run_the_gate_and_only_the_key_approves(tmp_path, box):
    gate = build_gate(gate_args(tmp_path), Instance("http://sandbox", box.transport()))
    app = gate_app(gate, "key", 8765)

    async def go():
        async with app.router.lifespan_context(app), \
                httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://127.0.0.1:8765") as http:
            async with Client(streamable_http_client("http://127.0.0.1:8765/mcp", http_client=http)) as mcp:
                refused = (await mcp.call_tool("resolve_incident", NOTES)).structured_content
                where = f"/approvals/{refused['approval']}/approve"
                assert (await http.post(where)).status_code == 403
                assert (await http.post(where, headers={"x-approver-key": "key"})).json()["status"] == "approved"
                assert (await http.post(where, headers={"x-approver-key": "key"})).status_code == 409
                return (await mcp.call_tool("resolve_incident", NOTES)).structured_content
    assert asyncio.run(go())["ok"] and len(box.outbox()) == 14

    async def from_another_page():
        async with app.router.lifespan_context(app), httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), base_url="http://evil.example") as http:
            return (await http.post("/mcp", json={}, headers={"accept": "application/json"})).status_code
    assert asyncio.run(from_another_page()) in (403, 421)


def test_a_gate_file_for_another_export_is_refused(tmp_path, box):
    args = gate_args(tmp_path)
    other = tmp_path / "us.xml"
    other.write_bytes((SAMPLE / "update-set.xml").read_bytes() + b"\n")
    args.update_set = other
    with pytest.raises(ValueError, match="another export"):
        build_gate(args, Instance("http://sandbox", box.transport()))


def test_an_instance_needs_https_and_a_login(monkeypatch):
    for name in ("INSTANCE_TOKEN", "INSTANCE_USER"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match="https"):
        instance_from("http://dev.example.com")
    with pytest.raises(ValueError, match="INSTANCE_TOKEN"):
        instance_from("https://dev.example.com")
    monkeypatch.setenv("INSTANCE_TOKEN", "t")
    assert instance_from("https://dev.example.com").http.headers["authorization"] == "Bearer t"


@pytest.mark.parametrize("failure, status", [(httpx.ReadTimeout("slow"), 424), (httpx.ConnectError("down"), 424)])
def test_an_instance_that_does_not_answer_gives_a_refusal_and_the_gate_goes_on(tmp_path, box, failure, status):
    broken = threading.Event()
    inner = box.transport()

    def answer(request):
        if broken.is_set():
            raise failure
        return inner.handle_request(request)
    gate = build_gate(gate_args(tmp_path), Instance("http://sandbox", httpx.MockTransport(answer)))
    broken.set()
    refused = gate.call("resolve_incident", NOTES)
    assert (refused["error"], refused["status"]) == ("instance_refused", status)
    broken.clear()
    assert gate.call("resolve_incident", NOTES)["error"] == "approval_required"


def test_the_saved_files_hold_no_answer_the_gate_would_not_check(tmp_path):
    gate_args(tmp_path)
    saved = json.loads((tmp_path / "gate.json").read_text())["tools"]
    assert saved["approve_change"]["connect"] is False and saved["resolve_incident"]["approve_people_over"] == 5
