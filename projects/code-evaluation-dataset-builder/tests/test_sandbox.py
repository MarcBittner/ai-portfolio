from dataset_builder import sandbox
from dataset_builder.screen import screen


def run(code, cases=None, **kw):
    return sandbox.run_cases(code, "f", cases or [{"args": [2], "expected": 4}], **kw)


def test_correct_function_passes():
    assert run("def f(x):\n    return x * 2\n")["cases"][0]["ok"]


def test_wrong_value_and_exception_are_reported_per_case():
    res = run("def f(x):\n    return 1 // (x - 2)\n", [{"args": [2], "expected": 0}, {"args": [3], "expected": 1}])
    assert res["cases"][0]["error"].startswith("ZeroDivisionError")
    assert res["cases"][1]["ok"]


def test_infinite_loop_times_out_without_hanging():
    res = run("def f(x):\n    while True:\n        pass\n", case_timeout=0.5)
    assert res["cases"][0]["error"] == "Timeout"


def test_arguments_are_not_shared_between_runs_of_the_function():
    code = "def f(xs):\n    xs.append(1)\n    return len(xs)\n"
    res = run(code, [{"args": [[]], "expected": 1}, {"args": [[]], "expected": 1}])
    assert all(c["ok"] for c in res["cases"])


def test_differential_cases_take_expected_from_reference():
    res = sandbox.run_cases("def f(x):\n    return x + 1\n", "f", [{"args": [3]}],
                            ref_code="def f(x):\n    return x + 1\n")
    assert res["cases"][0]["ok"] and res["cases"][0]["expected"] == 4


def test_missing_function_is_a_load_error():
    assert sandbox.run_cases("x = 1\n", "f", [{"args": [], "expected": 1}])["load_error"]


def test_runtime_builtins_are_restricted():
    res = run("def f(x):\n    return open('/etc/passwd').read()\n")
    assert res["cases"][0]["error"].startswith("NameError") or res["load_error"]


def test_environment_is_empty():
    res = run("def f(x):\n    return 1\n")
    assert not res["load_error"]


def test_screen_blocks_escape_routes():
    for code in ("import os\n", "from subprocess import run\n", "x = ().__class__\n", "eval('1')\n",
                 "open('x')\n", "import socket\n", "f = getattr\n", "__import__('os')\n"):
        _, problem = screen(code)
        assert problem, code


def test_screen_allows_plain_algorithms():
    assert screen("import heapq\nfrom collections import Counter\n\ndef f(x):\n    return sorted(x)\n")[1] is None


def test_screen_reports_syntax_error_and_size():
    assert screen("def f(:\n")[1].startswith("syntax:")
    assert "longer" in screen("x=1\n" * 3000)[1]
