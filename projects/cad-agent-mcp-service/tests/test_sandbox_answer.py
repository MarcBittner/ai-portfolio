"""How the child's answer travels: bounded, checked, and never held up by a full sandbox."""

import json
import os
import subprocess
import threading
import time

import pytest

from cad_agent import sandbox
from cad_agent.audit import AuditLog
from cad_agent.service import WORKERS, Service

AGENT = {"authorization": "Bearer demo-agent"}
PART = {"name": "p", "shape": "box", "dims": {"length": 10, "width": 10, "thickness": 5},
        "material": "abs", "holes": []}
LEAVE = "import json\nb = json.codecs.builtins\nout = json.codecs.sys.stdout\n"


def child_that_writes(monkeypatch, tmp_path, body: str) -> None:
    child = tmp_path / "child.py"
    child.write_text(f"import os, sys\nsys.stdin.read()\n{body}\n")
    monkeypatch.setattr(sandbox, "CHILD", child)


@pytest.mark.parametrize("fd", [1, 2])
def test_endless_output_is_cut_off(monkeypatch, tmp_path, fd):
    child_that_writes(monkeypatch, tmp_path, f"while True: os.write({fd}, b'x' * 65536)")
    started = time.monotonic()
    r = sandbox.run_script("x = 1", limits={"wall_s": 3})
    if fd == 1:
        assert r["status"] == "killed:output-limit" and r["error"] == "too much output"
        assert time.monotonic() - started < 2.5
    else:
        assert r["status"].startswith("killed:")
    assert len(json.dumps(r)) < 1000


def test_a_result_that_is_too_long_is_refused():
    r = sandbox.run_script("result = 'x' * 200000\n")
    assert r["status"] == "killed:output-limit" and "result" not in r


BAD = {
    "garbage": b"hello",
    "bad-utf8": b'{"status": "ok", "result": "\xff\xfe"}',
    "nothing": b"",
    "list": b"[]",
    "no-status": b'{"result": 1}',
    "status-type": b'{"status": ["ok"]}',
    "status-unknown": b'{"status": "PASS"}',
    "denied-type": b'{"status": "ok", "result": 1, "denied": "x"}',
    "denied-keys": b'{"status": "ok", "result": 1, "denied": [{"event": 1, "arg": "x"}]}',
    "files-type": b'{"status": "ok", "result": 1, "files_read": 7}',
    "error-type": b'{"status": "denied", "error": {"a": 1}}',
    "not-a-number": b'{"status": "ok", "result": NaN}',
    "infinite": b'{"status": "ok", "result": 1e999}',
    "half-a-character": b'{"status": "ok", "result": "\\ud800"}',
    "part-empty": b'{"status": "ok", "part": {}}',
    "part-type": b'{"status": "ok", "part": [1]}',
    "part-dims": json.dumps({"status": "ok", "part": PART | {"dims": {"length": "x"}}}).encode(),
    "part-size": json.dumps({"status": "ok", "part": PART | {"dims": PART["dims"] | {"width": -1}}}).encode(),
    "numbers-without-part": b'{"status": "ok", "properties": {"mass_g": "<b>1</b>"}}',
    "deep": b'{"status": "ok", "result": ' + b"[" * 500 + b"]" * 500 + b"}",
    "very-deep": b"[" * 60000,
    "two-answers": b'{"status": "ok", "result": 1}{"status": "ok", "result": 2}',
}


@pytest.mark.parametrize("name", list(BAD))
def test_a_malformed_answer_is_a_refusal_on_every_route(monkeypatch, tmp_path, client, name):
    child_that_writes(monkeypatch, tmp_path, f"os.write(1, {BAD[name]!r})")
    assert sandbox.run_script("x = 1")["status"] == "error"
    job = client.post("/api/jobs", headers=AGENT,
                      json={"tool": "run_cad_script", "args": {"code": "x = 1"}}).json()
    for _ in range(200):
        got = client.get(f"/api/jobs/{job['id']}")
        assert got.status_code == 200
        if got.json()["status"] not in ("queued", "running"):
            break
        time.sleep(0.03)
    assert got.json()["status"] == "failed"
    assert client.get("/api/jobs").status_code == 200
    r = client.post("/mcp", headers=AGENT, json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "run_cad_script", "arguments": {"code": "x = 1"}}})
    assert r.status_code == 200
    assert json.loads(r.json()["result"]["content"][0]["text"])["status"] == "error"


@pytest.mark.parametrize("code", ["result = float('nan')", "result = chr", "result = '\\ud800'",
                                  "r = []\nfor i in range(300):\n    r = [r]\nresult = r"])
def test_odd_values_from_a_real_script_stay_readable(code):
    json.dumps(sandbox.run_script(code), ensure_ascii=False, allow_nan=False).encode()


def test_a_script_that_is_not_valid_text_is_refused(client):
    r = client.post("/api/jobs", headers={**AGENT, "content-type": "application/json"},
                    content=b'{"tool": "run_cad_script", "args": {"code": "x = \'\\ud800\'"}}')
    assert r.status_code == 200
    assert client.get("/api/jobs").status_code == 200
    assert sandbox.run_script("x = '\ud800'")["error"] == "script is not valid text"


@pytest.mark.parametrize("code", ["x = " + "(" * 2900 + ")" * 2900, "x = " + "-" * 5900 + "1",
                                  "x = 1" + "+1" * 2900, "x = 'a\0b'", "x" + ".a" * 2900,
                                  "x = " + "[" * 150 + "]" * 150])
def test_code_that_strains_the_parser_ends_in_an_answer(code):
    r = sandbox.run_script(code)
    assert r["status"] in ("ok", "error", "killed:memory-limit", "killed:signal-11")


def test_a_message_that_is_nested_too_deeply_is_a_parse_error(client):
    r = client.post("/mcp", content=b"[" * 100000, headers=AGENT)
    assert r.status_code == 400


def test_what_a_script_prints_does_not_become_the_answer():
    forged = json.dumps({"status": "ok", "result": "forged"})
    r = sandbox.run_script(LEAVE + f"out.write({forged!r})\nout.flush()\nresult = 'real'\n")
    assert r["status"] == "ok" and r["result"] == "real"
    r = sandbox.run_script(LEAVE + f"out.write({forged!r})\nout.flush()\nraise b.SystemExit\n")
    assert r["status"] == "error" and "forged" not in str(r)


def test_the_numbers_of_a_part_do_not_come_from_the_script():
    r = sandbox.run_script("cad.dfm_check = lambda p: []\npart = cad.box(10, 10, 0.5)\n")
    assert [f["rule"] for f in r["dfm"]] == ["min-thickness"]


def test_a_crash_can_write_no_dump(monkeypatch):
    if os.geteuid() == 0:
        pytest.skip("root owns every process entry, so the sign looked for here says nothing")
    started = []
    real = subprocess.Popen

    def popen(*a, **k):
        started.append(real(*a, **k))
        return started[-1]
    monkeypatch.setattr(sandbox.subprocess, "Popen", popen)
    t = threading.Thread(target=sandbox.run_script, args=("while True:\n    pass\n",))
    t.start()
    seen = False
    while t.is_alive() and not seen:
        time.sleep(0.02)
        if started:
            try:
                entry = f"/proc/{started[0].pid}/limits"
                with open(entry) as f:
                    core = next(line for line in f if line.startswith("Max core file size")).split()
                seen = os.stat(entry).st_uid == 0 and core[4:6] == ["0", "0"]
            except (FileNotFoundError, ProcessLookupError):
                break
    t.join()
    assert seen


def test_a_full_sandbox_answers_busy_at_once(client):
    with sandbox.slot(wait=True), sandbox.slot(wait=True):
        started = time.monotonic()
        r = client.post("/api/redteam")
        assert r.status_code == 503 and "busy" in r.json()["detail"]
        r = client.post("/mcp", headers=AGENT, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "run_cad_script", "arguments": {"code": "x = 1"}}}).json()["result"]
        assert r["isError"] and json.loads(r["content"][0]["text"])["control"] == "busy"
        assert time.monotonic() - started < 1


def test_a_direct_call_does_not_wait_behind_queued_jobs():
    svc = Service(AuditLog(":memory:"))
    p = svc.tokens.resolve("Bearer demo-agent")
    for _ in range(WORKERS):
        assert svc.submit(p, "run_cad_script", {"code": "while True:\n    pass\n"})["status"] == "queued"
    assert svc.submit(p, "run_cad_script", {"code": "x = 1"}, now=True)["control"] == "busy"
    for jid in list(svc.jobs):
        svc.wait(jid)


def test_the_children_and_the_server_fit_the_container():
    conf = (sandbox.CHILD.parents[2] / "oracle.conf").read_text()
    container = int(conf.split("MEM=")[1].split("m")[0])
    assert 2 * sandbox.LIMITS["mem_mb"] <= container - 128
