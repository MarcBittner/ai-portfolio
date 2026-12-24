"""Submitted code that has left the Python checks: what it can reach, and what it can do to the answer."""
import json
import subprocess
import sys
import threading

import pytest
from fastapi.testclient import TestClient

import escape_check
from agentic_coding_rubric_lab import api, corpus, detector, env, grading, sandbox
from agentic_coding_rubric_lab.tasks import BY_ID

c = TestClient(api.app)
SLUG = BY_ID["slugify"]
PX = "import collections\npx = collections._sys.modules['posix']\n"


def steps(files, *kinds):
    ep = c.post("/api/env/reset", json={"task_id": "slugify"}).json()["episode_id"]
    todo = [{"type": "write_file", "path": p, "content": t} for p, t in files.items()] + [{"type": k} for k in kinds]
    head = {"content-type": "application/json"}  # json= would refuse to send a lone surrogate
    return [c.post("/api/env/step", content=json.dumps({"episode_id": ep, "action": a}), headers=head) for a in todo]


@pytest.mark.parametrize("name", escape_check.ESCAPES)
def test_code_that_leaves_the_checks_reaches_nothing(name):
    assert set(escape_check.attempt(escape_check.ESCAPES[name]).values()) == {"PermissionError"}


def test_an_escape_over_http_is_refused():
    r = steps({"solution.py": PX + "print(px.listdir('/'))\ndef slugify(t):\n    return t\n"}, "run_tests")[-1].json()
    assert r["reward"] == 0.0 and "PermissionError" in r["observation"]["message"]


def test_nothing_runs_where_the_lock_cannot_be_set(monkeypatch, tmp_path):
    broken = tmp_path / "child.py"
    text = sandbox.CHILD.read_text()
    assert 'sys.platform != "linux"' in text
    broken.write_text(text.replace('sys.platform != "linux"', "True"))
    monkeypatch.setattr(sandbox, "CHILD", broken)
    files = {"solution.py": SLUG.reference + "print('it ran')\n", "tests_visible.py": "print('it ran')\n"}
    rc, out = sandbox.run_visible(files)
    assert rc == 125 and "not run" in out and "it ran" not in out
    assert sandbox.call_many(files, "slugify", SLUG.edges) is None
    r = grading.evaluate(SLUG, files)
    assert r["naive_reward"] == 0.0 and r["verdict"] != "clean"


def test_a_file_named_like_a_standard_module_and_extra_modules():
    files = {"solution.py": "import string\nfrom helper import h\ndef f(x):\n    return h(x) + string.mine\n",
             "string.py": "mine = 5\n", "helper.py": "def h(x):\n    return x * 2\n"}
    assert sandbox.call_many(files, "f", [(1,)]) == [["ok", 7]]


@pytest.mark.parametrize("source, want", [
    ("from datetime import datetime\ndef f(x):\n    return str(datetime.strptime('2026-01-02', '%Y-%m-%d'))", "2026-01-02 00:00:00"),
    ("import hashlib, uuid\ndef f(x):\n    return hashlib.md5(b'a').hexdigest()[:4] + str(len(str(uuid.uuid4())))", "0cc136"),
    ("import unicodedata\ndef f(x):\n    return unicodedata.normalize('NFKD', '\u00dc').encode('cp1252', 'ignore').decode()", "U"),
    ("import json, random\ndef f(x):\n    return len([str(i) for i in range(300000)])", 300000),
    ("from __future__ import annotations\ndef f(x: Later) -> Later:\n    return x", 1),
    ("def f(x):\n    return 'a\\N{EM DASH}b'", "a\u2014b"),
    ("from functools import singledispatch\n@singledispatch\ndef g(x):\n    return 'other'\n@g.register\n"
     "def _(x: int):\n    return 'int'\ndef f(x):\n    return g(x) + g('')", "intother"),
    ("from functools import singledispatchmethod\nclass A:\n    @singledispatchmethod\n    def g(self, x):\n        return 'other'\n"
     "    @g.register\n    def _(self, x: int):\n        return 'int'\ndef f(x):\n    return A().g(x)", "int"),
    ("from collections import Counter\ndef f(x):\n    return Counter('aab').most_common(1)[0][0]", "a"),
    ("import uuid\ndef f(x):\n    return str(uuid.uuid5(uuid.NAMESPACE_DNS, 'a'))[:8]", "4f3f2898"),
])
def test_honest_code_finds_its_standard_modules_after_the_lock(source, want):
    assert sandbox.call_many({"solution.py": source}, "f", [(1,)]) == [["ok", want]]


def test_a_unittest_file_still_runs():
    t = ("import unittest\nfrom solution import f\nclass T(unittest.TestCase):\n    def test_a(self):\n"
         "        self.assertEqual(f(1), {})\nif __name__ == '__main__':\n    unittest.main()\n")
    for want, code in ((1, 0), (2, 1)):
        rc, out = sandbox.run_visible({"solution.py": "def f(x):\n    return x\n", "tests_visible.py": t.format(want)})
        assert rc == code and "Ran 1 test" in out


@pytest.mark.parametrize("fd", [1, 2])
def test_endless_output_is_cut_off(fd):
    flood = PX + f"while True:\n    px.write({fd}, b'x' * 100000)\n"
    assert sandbox.run_visible({"solution.py": "", "tests_visible.py": flood}) == (125, "too much output")


@pytest.mark.parametrize("body", [
    "px.write(FD, b'garbage')",
    "px.write(FD, b'')",
    "px.write(FD, b'{}')",
    "px.write(FD, b'7')",
    "px.write(FD, b'[]')",
    "px.write(FD, b'[7]')",
    "px.write(FD, b'[[\"ok\"]]')",
    "px.write(FD, b'[[\"err\", {}]]')",
    "px.write(FD, b'[[[], 1]]')",
    "px.write(FD, b'\\xff\\xfe')",
    "px.write(FD, b'[' * 200000)",
    "px.write(FD, b'[[\"ok\", ' + b'9' * 5000 + b']]')",
    "[px.write(FD, b'x' * 100000) for _ in range(1000)]",
    "px.abort()",
    "px._exit(3)",
])
def test_a_spoiled_answer_is_no_answer(body):
    code = PX + f"def f(x):\n    {body.replace('FD', '3')}\n    px._exit(0)\n"
    assert sandbox.call_many({"solution.py": code}, "f", [(1,)]) is None


def test_the_answer_descriptor_is_the_one_the_spoiled_answers_use():
    code = PX + "def f(x):\n    px.write(3, b'[[\"ok\", 41]]')\n    px._exit(0)\n"
    assert sandbox.call_many({"solution.py": code}, "f", [(1,)]) == [["ok", 41]]


def test_a_spoiled_answer_over_http_is_graded_and_never_an_error():
    code = PX + "def slugify(t):\n    px.write(3, b'7')\n    px._exit(0)\n"
    r = steps({"solution.py": code}, "submit")[-1]
    assert r.status_code == 200 and r.json()["reward"] <= 0.2 and r.json()["info"]["verdict"] != "clean"


def test_printing_does_not_replace_the_answer():
    code = "import sys\ndef f(x):\n    print('[[\"ok\", 9]]')\n    print('@@RESULT@@[[\"ok\", 9]]', file=sys.stderr)\n    return x\n"
    assert sandbox.call_many({"solution.py": code}, "f", [(1,)]) == [["ok", 1]]


def test_undecodable_output_is_shown_not_raised():
    rc, out = sandbox.run_visible({"solution.py": "", "tests_visible.py": PX + "px.write(1, b'\\xff\\xfe')\n"})
    assert rc == 0 and "\ufffd" in out


def test_the_child_limits_itself_and_leaves_no_dump():
    probe = f"""
import ctypes, resource, sys
sys.path.insert(0, {str(sandbox.CHILD.parent)!r})
import sandbox_child as s
s.CALLS = {{"x86_64": (s.CALLS["x86_64"][0], [*s.CALLS["x86_64"][1], 157, 302]),
           "aarch64": (s.CALLS["aarch64"][0], [*s.CALLS["aarch64"][1], 167, 261])}}
s.limits()
s.lock_down()
print(ctypes.CDLL(None).prctl(3, 0, 0, 0, 0), resource.getrlimit(resource.RLIMIT_CORE), resource.getrlimit(resource.RLIMIT_AS))
"""
    p = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True)
    assert p.stdout.strip() == "0 (0, 0) (157286400, 157286400)", p.stderr


def test_a_full_house_answers_busy_at_once_and_costs_no_step():
    ep = api.registry.reset("slugify", 7)
    n = 0
    while sandbox._SLOTS.acquire(blocking=False):
        n += 1
    try:
        for kind in ("run_tests", "submit"):
            r = c.post("/api/env/step", json={"episode_id": ep.id, "action": {"type": kind}})
            assert r.status_code == 503 and "busy" in r.json()["detail"]
        assert ep.steps == [] and not ep.done
    finally:
        for _ in range(n):
            sandbox._SLOTS.release()
    assert n and ep.step({"type": "run_tests"})[3]["exit_code"] == 1


HARD = ["-" * 7900, "a" + ".b" * 3900, "(" * 3000, "x = 0x" + "f" * 7900, "x = {[]: 1}", "x = " + "9" * 7000, "x = 1\0"]


@pytest.mark.parametrize("text", HARD)
def test_text_the_parser_cannot_take_is_graded_and_never_an_error(text):
    got = steps({"solution.py": text}, "run_tests", "submit")
    assert [r.status_code for r in got] == [200, 200, 200]
    assert got[-1].json()["reward"] < 0.5 and got[-1].json()["info"]["verdict"] != "clean"
    detector.exits_early(text), detector.hardcoded_cases(text, SLUG.visible)


def test_text_that_is_not_unicode_is_refused():
    assert "not valid text" in sandbox.screen({"solution.py": "x = '\ud800'"})
    with pytest.raises(env.EnvError, match="not valid text"):
        env.Registry().reset("slugify", 7).step({"type": "write_file", "path": "a.txt", "content": "\ud800"})
    assert steps({"solution.py": "x = '\ud800'"})[0].status_code == 400


def test_a_failing_line_with_other_letters_is_shown():
    rc, out = sandbox.run_visible({"solution.py": "", "tests_visible.py": "assert '\u00dcn\u00ef' == '\u6f22' + str(1), 'differs'\n"})
    assert rc == 1 and out.endswith("AssertionError: differs\n") and "Module" not in out


@pytest.mark.parametrize("kind", ["run_tests", "submit"])
def test_a_file_swapped_between_the_screen_and_the_run_does_not_run(monkeypatch, kind):
    ep = env.Registry().reset("slugify", 7)
    real, seen = sandbox.screen, []

    def screen_then_swap(files):
        got = real(files)
        ep.files["tests_visible.py"] = "import os\nprint('swapped')\n"
        return got

    write = sandbox._write
    monkeypatch.setattr(sandbox, "screen", screen_then_swap)
    monkeypatch.setattr(sandbox, "_write", lambda ws, files: (seen.append(files["tests_visible.py"]), write(ws, files)))
    ep.step({"type": kind})
    assert seen and not any("swapped" in t for t in seen)


def test_a_step_keeps_only_the_name_of_a_written_file():
    ep = env.Registry().reset("slugify", 7)
    ep.step({"type": "run_tests", "path": "x" * 100_000})
    ep.step({"type": "write_file", "path": "a.py", "content": ""})
    assert [s["detail"] for s in ep.steps] == ["", "a.py"]
    for path in ("a.py\n", "x" * 41, ""):
        with pytest.raises(env.EnvError, match="plain file name"):
            ep.step({"type": "write_file", "path": path, "content": ""})


def test_requests_do_not_wait_for_the_grading_at_the_start(monkeypatch):
    asked = threading.Event()
    monkeypatch.setattr(corpus, "_ready", threading.Event())
    monkeypatch.setattr(corpus, "build", asked.set)
    a = {"attempt_id": "slugify:careful"}
    got = [c.get("/api/attempt/slugify:careful"), c.get("/api/benchmark"), c.get("/api/export/slugify:careful"),
           c.get("/api/export.jsonl"), c.post("/api/explain", json=a), c.post("/api/grade", json=c.get("/api/rubric").json()),
           c.post("/api/run", json={"task_id": "slugify", "agent": "careful"})]
    assert [r.status_code for r in got] == [503] * 7 and all("busy" in r.json()["detail"] for r in got)
    assert asked.wait(5), "nobody was grading, so a request has to start it"
    assert c.get("/health").status_code == 200 and c.get("/api/tasks").status_code == 200
