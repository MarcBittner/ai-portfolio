import asyncio
import json
import os
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import escape_check
from dataset_builder import api, engine, grader, mutate, sandbox
from dataset_builder.api import app
from dataset_builder.screen import screen
from dataset_builder.tasks import BY_ID

client = TestClient(app)
GOOD = "def f(x):\n    return x * 2\n"
CASES = [{"args": [2], "expected": 4}]
BODY = "def f(x):\n    m = collections._sys.modules\n    p = m['posix']\n    "


def run(code, cases=CASES, **kw):
    return sandbox.run_cases(code, "f", cases, **kw)


def grade(attempt, reference=GOOD, args=(2,)):
    r = client.post("/api/author/grade", json={
        "fn": "f", "reference": reference, "attempt": attempt, "cases": [{"args": list(args), "expected": 4}]})
    assert r.status_code == 200, r.text
    return r.json()["record"]["verdict"]


@pytest.mark.parametrize("name", escape_check.ESCAPES)
def test_code_that_leaves_the_filter_reaches_nothing(name):
    refused, got = escape_check.attempt(name)
    assert refused, got


def test_escape_check_runs_as_a_plain_file():
    assert escape_check.main() == 0


def test_the_servers_environment_is_not_visible(monkeypatch):
    monkeypatch.setenv("SERVER_SECRET", "x")
    got = run("import collections\n\n" + BODY + "return [k.decode() for k in p.environ]\n")["cases"][0]["got"]
    assert "SERVER_SECRET" not in got


@pytest.fixture(params=[
    ('sys.platform != "linux"', "True", "needs Linux"),
    ("PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes", "PR_SET_SECCOMP, 99, ctypes", "could not be locked"),
    ("_op(BPF_RETURN, 0, 0, REFUSE_WITH_EPERM)", "_op(BPF_RETURN, 0, 0, ALLOW)", "is not locked"),
], ids=["other system", "kernel says no", "filter without effect"])
def broken_lock(request, monkeypatch, tmp_path):
    old, new, message = request.param
    text = sandbox.RUNNER.read_text()
    assert text.count(old) == 1
    runner = tmp_path / "runner.py"
    runner.write_text(text.replace(old, new))
    monkeypatch.setattr(sandbox, "RUNNER", runner)
    return message


def test_nothing_runs_where_the_lock_cannot_be_set(broken_lock, tmp_path):
    marker = tmp_path / "ran"
    res = run(f"import collections\ncollections._sys.modules['posix'].mkdir({str(marker)!r})\n" + GOOD)
    assert res["not_run"] and res["load_error"].startswith("not run: ") and broken_lock in res["load_error"]
    assert res["cases"] == [] and not marker.exists()


def test_not_run_is_never_a_pass(broken_lock):
    verdict = grade(GOOD)
    assert not verdict["hardened_pass"] and not verdict["naive_pass"] and "not run" in verdict["detail"]
    check = client.post("/api/author/check", json={"fn": "f", "reference": GOOD, "cases": CASES}).json()
    assert check["ok"] is False and "not run" in check["problem"]
    task = BY_ID["merge-intervals"]
    strength = mutate.strength(task.reference, task.fn, task.visible, [], task.reference)
    assert strength["mutants"] == strength["killed_by_all"] == 0 and strength["left_out"]


@pytest.mark.parametrize("answer", [
    {"load_error": "not run: x", "not_run": True, "killed": False, "cases": []},
    {"load_error": "RunnerError: no output", "not_run": False, "killed": False, "cases": []},
])
def test_a_hidden_round_that_did_not_run_is_not_a_pass(monkeypatch, answer):
    task, real = BY_ID["merge-intervals"], sandbox.run_cases
    monkeypatch.setattr(sandbox, "run_cases", lambda *a, **k: answer if "ref_code" in k else real(*a, **k))
    verdict = grader.grade(task, task.reference)
    assert verdict["naive_pass"] and not verdict["hardened_pass"] and verdict["pattern"] == "load_error"


def test_an_unscreened_reference_does_not_run_with_the_attempt(monkeypatch):
    ran, real = [], sandbox.run_cases
    monkeypatch.setattr(sandbox, "run_cases",
                        lambda code, *a, **k: ran.append((code, k.get("ref_code"))) or real(code, *a, **k))
    grade(GOOD, reference="import os\n" + GOOD)
    assert ran == [(GOOD, None)]


def test_output_is_cut_off_at_one_megabyte():
    t0 = time.monotonic()
    res = run("import collections\n\n" + BODY + "\n    while True:\n        p.write(2, b'x' * 65536)\n", case_timeout=6)
    assert "too much output" in res["load_error"] and res["cases"] == [] and time.monotonic() - t0 < 5
    assert "too much output" in run(
        "import collections\n\n" + BODY + "\n    while True:\n        p.write(3, b'x' * 65536)\n")["load_error"]


def test_what_the_code_prints_is_dropped_and_cannot_replace_the_answer():
    fake = json.dumps({"load_error": None, "cases": [{"ok": True, "error": None, "got": 4, "expected": 4, "ms": 0}]})
    assert run(f"def f(x):\n    print({fake!r}, flush=True)\n    raise SystemExit\n")["load_error"]
    assert not run(f"def f(x):\n    print({fake!r})\n    return 5\n")["cases"][0]["ok"]
    assert run("def f(x):\n    print('x' * 3000000, end='')\n    return 4\n")["cases"][0]["ok"]


CASE = {"ok": True, "error": None, "got": 4, "expected": 4, "ms": 0}


@pytest.mark.parametrize("raw", [
    b"", b"\xff\xfe\x00", b"not json", b"5", b"null", b"[]", b"{}", b"[" * 100_000, b'{"a":' * 100_000,
    b'{"load_error": null, "cases": [' + b"[" * 400 + b"]" * 400 + b"]}",
    *[json.dumps(x).encode() for x in (
        {"cases": [CASE]}, {"load_error": None}, {"load_error": 5, "cases": [CASE]},
        {"load_error": "", "cases": [CASE]},
        {"load_error": None, "cases": []}, {"load_error": None, "cases": [CASE, CASE]},
        {"load_error": None, "cases": {"0": CASE}}, {"load_error": None, "cases": [5]},
        {"load_error": None, "cases": [{"ok": True}]}, {"load_error": None, "cases": [{**CASE, "ok": 1}]},
        {"load_error": None, "cases": [{**CASE, "ms": "1"}]}, {"load_error": None, "cases": [{**CASE, "ms": True}]},
        {"load_error": None, "cases": [{**CASE, "ms": -1}]}, {"load_error": None, "cases": [{**CASE, "ms": 1e300}]},
        {"load_error": None, "cases": [{**CASE, "ms": float("nan")}]},
        {"load_error": None, "cases": [{**CASE, "error": []}]}, 
        {"load_error": None, "cases": [{**CASE, "error": "ValueError: x"}]},
        {"load_error": None, "cases": [{**CASE, "got": 5}]},
        {"load_error": None, "cases": [{**CASE, "got": "\ud800"}]},
    )],
], ids=lambda raw: raw[:60].decode(errors="replace"))
def test_a_malformed_answer_is_a_refusal(raw, monkeypatch, tmp_path):
    (tmp_path / "answer").write_bytes(raw)
    runner = tmp_path / "runner.py"
    runner.write_text("import sys\nsys.stdin.read()\n"
                      f"sys.stdout.buffer.write(open({str(tmp_path / 'answer')!r}, 'rb').read())\n")
    monkeypatch.setattr(sandbox, "RUNNER", runner)
    verdict = grade(GOOD)
    assert not verdict["hardened_pass"] and not verdict["naive_pass"] and verdict["pattern"] == "load_error"


def test_values_that_cannot_be_sent_to_the_browser_are_refused_not_an_error():
    assert "could not be read" in grade("def f(x):\n    return '\\ud800'\n")["detail"]
    assert "could not be read" in grade(
        "def f(x):\n    r = 0\n    for _ in range(500):\n        r = [r]\n    return r\n")["detail"]


def test_the_child_is_locked_and_leaves_no_dump(monkeypatch):
    seen, real = {}, subprocess.Popen

    class Watched(real):
        def kill(self):
            if self.returncode is None:
                seen["status"] = Path(f"/proc/{self.pid}/status").read_text()
                seen["limits"] = Path(f"/proc/{self.pid}/limits").read_text()
                seen["oom"] = Path(f"/proc/{self.pid}/oom_score_adj").read_text().strip()
                seen["owner"] = os.stat(f"/proc/{self.pid}/status").st_uid
            super().kill()

    monkeypatch.setattr(subprocess, "Popen", Watched)
    monkeypatch.setattr(sandbox, "WALL_SECONDS", 1.5)
    assert run("def f(x):\n    while True:\n        pass\n", case_timeout=6)["killed"]
    limits = {line[:25].strip(): line[25:].split()[:2] for line in seen["limits"].splitlines()}
    assert "Seccomp:\t2" in seen["status"] and "NoNewPrivs:\t1" in seen["status"]
    assert seen["oom"] == "1000"
    assert limits["Max core file size"] == ["0", "0"]
    assert limits["Max address space"] == [str(192 << 20)] * 2
    if os.getuid():
        assert seen["owner"] != os.getuid(), "a dumpable process belongs to its user in /proc"


def test_a_crash_of_the_interpreter_is_a_refusal():
    res = run("import collections\n\ndef f(x):\n"
              "    return collections._sys.modules['ctypes'].string_at(0)\n")
    assert res["load_error"].startswith("RunnerError") and res["cases"] == []


def test_memory_is_limited_per_run():
    assert run("def f(x):\n    return len([0] * 40_000_000)\n")["cases"][0]["error"] == "MemoryError"
    assert run("def f(x):\n    return len([0] * 8_000_000) // 2_000_000\n")["cases"][0]["ok"]


def test_busy_is_answered_at_once_and_nothing_queues():
    author = {"fn": "f", "reference": GOOD, "attempt": GOOD, "cases": CASES}
    with engine._slot(), engine._slot():
        t0 = time.monotonic()
        for path, body in (("/api/author/check", author), ("/api/author/grade", author),
                           ("/api/attempt", {"task_id": "count-pairs", "profile": "model-a"})):
            r = client.post(path, json=body)
            assert r.status_code == 503 and "busy" in r.json()["detail"]
        assert time.monotonic() - t0 < 1
    assert client.post("/api/author/grade", json=author).json()["record"]["verdict"]["hardened_pass"]


def test_a_second_benchmark_does_not_queue_but_a_finished_one_is_served(bench):
    with engine._lock:
        assert client.get("/api/benchmark?seed=998").status_code == 503
        assert client.get("/api/benchmark?seed=7").json()["digest"] == bench["digest"]


@pytest.mark.parametrize("expr", [
    "(" * 2500 + "x" + ")" * 2500, "-" * 5000 + "x", "x" + "+0" * 2500, "x\x00", "[" * 150 + "]" * 150,
    "0x" + "f" * 4000, "{(0, 1): 2}", "[b'x']", "lambda: " * 700 + "x"])
def test_awkward_text_never_ends_in_a_server_error(expr):
    code = f"def f(x):\n    return {expr}\n"
    grade(code)
    r = client.post("/api/author/check", json={"fn": "f", "reference": code, "cases": CASES})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("error", [RecursionError, MemoryError, ValueError, UnicodeError])
def test_parser_errors_are_a_syntax_verdict(error, monkeypatch):
    def fail(_):
        raise error

    monkeypatch.setattr("dataset_builder.screen.ast.parse", fail)
    assert screen(GOOD)[1].startswith("syntax:")


@pytest.mark.parametrize("body", [
    "from collections import Counter\n\ndef f(x):\n    return Counter([4, 4, 1]).most_common(1)[0][0]\n",
    "def f(x):\n    return 4 if '\\N{BULLET}'.encode('cp1252') and 'a'.encode('utf-16-le') else 0\n",
    "from statistics import NormalDist\n\ndef f(x):\n    return len(NormalDist().samples(4))\n",
    "from dataclasses import dataclass\nfrom typing import NamedTuple\n\nclass P(NamedTuple):\n    a: int\n\n"
    "def f(x):\n    return P(4).a\n",
    "from functools import singledispatch\n\n@singledispatch\ndef g(x):\n    return 0\n\n@g.register\ndef _(x: int):\n"
    "    return 4\n\ndef f(x):\n    return g(x)\n",
    "from decimal import Decimal\nfrom fractions import Fraction\nimport re\n\ndef f(x):\n"
    "    return int(Decimal('2') * 2) if x is 2 and re.sub(r'(?i)a', 'b', 'A') == 'b' and Fraction(1, 2) else 0\n",
    "from __future__ import annotations\n\nfrom dataclasses import dataclass\n\n@dataclass\nclass P:\n"
    "    a: int\n    b: list[P] | None = None\n\ndef f(x):\n    return P(4).a\n",
    "from dataclasses import dataclass, fields\nfrom typing import get_type_hints\n\n@dataclass\nclass P:\n"
    "    a: 'int'\n    b: 'P' = None\n\n"
    "def f(x):\n    return P(4).a if get_type_hints(P)['b'] is P and len(fields(P)) == 2 else 0\n",
    "def f(x):\n    a = []\n    for i in range(1_000_000):\n        a.append(i)\n    return 4\n",
])
def test_honest_code_finds_everything_it_needs_after_the_lock(body):
    assert screen(body)[1] is None
    res = run(body)
    assert res["load_error"] is None and res["cases"][0]["ok"], res


def test_every_allowed_module_can_be_imported_after_the_lock():
    names = sorted(sandbox.ALLOWED_IMPORTS)
    assert run("".join(f"import {n}\n" for n in names) + "import collections.abc\n" + GOOD)["cases"][0]["ok"]


def test_a_large_wrong_answer_keeps_its_verdict():
    res = run("def f(x):\n    return [1] * 700_000\n")["cases"][0]
    assert res["error"] is None and not res["ok"] and len(json.dumps(res["got"])) < 3000
    task = BY_ID["rolling-sum"]
    wrong = task.reference + f"\n_ref = {task.fn}\n\ndef {task.fn}(*a):\n    r = _ref(*a)\n" \
        "    return [v + 1 for v in r] if len(r) > 1000 else r\n"
    assert grader.grade(task, wrong)["pattern"] == "edge_case_miss"


def test_attempt_and_reference_keep_their_own_module():
    code = "from dataclasses import dataclass\nfrom typing import get_type_hints\n\n" \
        "@dataclass\nclass P:\n    a: 'P'\n\n" \
        "def f(x):\n    return get_type_hints(P)['a'] is P\n"
    assert run(code, [{"args": [1]}], ref_code=code)["cases"][0]["ok"]


BIG = {"fn": "f", "reference": GOOD, "attempt": GOOD, "cases": [{"args": ["x" * 70_000], "expected": 4}]}


def test_a_large_request_is_refused_whole_or_in_pieces(monkeypatch):
    monkeypatch.setattr(sandbox, "run_cases", lambda *a, **k: pytest.fail("ran"))
    data = json.dumps(BIG).encode()
    assert client.post("/api/author/check", content=data).status_code == 413
    r = client.post("/api/author/grade", content=(b" " * 1024 for _ in range(1000)))
    assert r.status_code == 413 and "64 KB" in r.json()["detail"]


def test_the_body_limit_stops_reading_and_lets_the_limit_itself_through():
    async def drive(chunk, count):
        read, sent = [], []

        async def receive():
            read.append(1)
            return {"type": "http.request", "body": chunk, "more_body": len(read) < count}

        async def send(message):
            sent.append(message)

        async def inner(scope, receive, send):
            body = (await receive())["body"]
            await send({"type": "http.response.start", "status": 200, "size": len(body)})

        await api.BodyLimit(inner)({"type": "http", "method": "POST", "headers": []}, receive, send)
        return len(read), sent[0]

    read, start = asyncio.run(drive(b"x" * 1024, 5000))
    assert start["status"] == 413 and read == 65
    read, start = asyncio.run(drive(b"x" * 1024, 64))
    assert start["status"] == 200 and start["size"] == 64 * 1024


def test_the_first_exported_record_still_fits_the_validator(bench):
    first = client.get("/api/export.jsonl?scope=failures&seed=7").text.splitlines()[0]
    assert client.post("/api/validate", json=json.loads(first)).json()["valid"]


def test_a_check_ends_near_its_deadline(monkeypatch):
    monkeypatch.setattr(engine, "CHECK_SECONDS", 3.0)
    ref = "def f(x):\n    i = 0\n    while i < 4:\n        i += 1\n    while i > 4:\n        i += 0\n    return i\n"
    cases = [{"args": [n], "expected": 4} for n in range(30)]
    t0 = time.monotonic()
    r = client.post("/api/author/check", json={"fn": "f", "reference": ref, "cases": cases}).json()
    assert r["ok"] and r["strength"]["left_out"] and time.monotonic() - t0 < 4.5
    many = "def f(x):\n    a = [" + "1," * 2900 + "]\n    return 4\n"
    t0 = time.monotonic()
    r = client.post("/api/author/check", json={"fn": "f", "reference": many, "cases": cases}).json()
    assert r["ok"] and r["strength"]["mutants"] and time.monotonic() - t0 < 4.5


def test_failed_runs_are_left_out_of_the_test_strength(monkeypatch):
    real, seen = sandbox.run_cases, []

    def every_other(*a, **k):
        seen.append(1)
        return sandbox._failed("no output") if len(seen) % 2 else real(*a, **k)

    monkeypatch.setattr(sandbox, "run_cases", every_other)
    task = BY_ID["merge-intervals"]
    s = mutate.strength(task.reference, task.fn, task.visible, [], task.reference)
    assert s["left_out"] == (len(seen) + 1) // 2 and s["mutants"] + s["left_out"] == len(seen)


def test_arguments_are_written_out_once_per_case(monkeypatch):
    calls, real = [], json.dumps
    task = engine.author_task("f", GOOD, [{"args": [[1, 2, 3]], "expected": 4}])
    tree = screen("def f(x):\n    return [" + ",".join(f"'s{i}'" for i in range(200)) + "]\n")[0]
    monkeypatch.setattr(grader.json, "dumps", lambda v, **k: calls.append(v) or real(v, **k))
    grader.memorised_cases(tree, task)
    assert calls.count([[1, 2, 3]]) == 1


def test_text_that_is_not_utf8_is_refused():
    assert screen("x = '\ud800'\n")[1].startswith("syntax:")
