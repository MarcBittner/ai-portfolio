import pytest

from falsepass.module import Bench, PortSpec, QueueSpec, Spec
from falsepass.script import ScriptError, parse, run


def go(source):
    return run(parse(source), Spec(ports={"ATTITUDE": PortSpec(100)}, queues={"COMMAND": QueueSpec(8)}))


def test_failure_names_the_line_and_the_value_seen():
    out = go('def test_x(bench):\n    bench.write("ATTITUDE", 1)\n    bench.wait(50)\n'
             '    assert bench.read("ATTITUDE").status == "INVALID"\n')
    assert (out.result, out.line) == ("fail", 4)
    assert '"VALID"' in out.message and '"INVALID"' in out.message


def test_bare_steps_loops_and_arithmetic():
    out = go("total = 0\nfor i in range(8):\n    assert bench.send('COMMAND', i * 2) == 'OK'\n    total = total + i\n"
             "assert total == 28 and not bench.restarts('MAINT')\nassert 0 <= bench.now() < 1\n")
    assert (out.result, out.asserts) == ("pass", 10)


def test_a_crash_inside_the_test_is_a_failed_test_not_a_pass():
    assert go("assert bench.takeover_ms() <= 300").result == "fail"
    assert go("x = 1 // 0").result == "fail"


@pytest.mark.parametrize(("source", "why"), [
    ("import os", "line 1"),
    ("bench.wait(5)\nbench.__class__", "line 2"),
    ("open('/etc/passwd')", "bench"),
    ("bench.explode()", "explode"),
    ("if True:\n    pass", "if"),
    ("while True:\n    pass", "while"),
    ("x = 'a' * 99", "number"),
    ("x = 2 ** 99", "not supported"),
    ("bench.wait(5); assert True", "own line"),
    ("for i in range(3): bench.wait(1)", "own line"),
    ("assert (", "line 1"),
    ("x = 99999999999999", "too large"),
    ("bench.wait(" + "-" * 3000 + "1)", "line 1"),
    ("", "no steps"),
    ("def a(bench):\n    pass\ndef b(bench):\n    pass", "one test"),
    ("def a(x):\n    pass", "bench"),
    ("x = 'a\0'", "line 1"),
])
def test_everything_outside_the_small_language_is_refused(source, why):
    with pytest.raises(ScriptError, match=why):
        out = go(source)
        if out.result == "error":
            raise ScriptError(out.message)


def test_runaway_loop_is_stopped():
    out = go("for i in range(1000000000):\n    x = i")
    assert out.result == "error" and "steps" in out.message


@pytest.mark.parametrize("call", ["bench.wait()", "bench.wait(1, 2)", "bench.wait(sec=3)", "bench.wait('5')",
                                  "bench.write('ATTITUDE')", "bench.wait(-1)", "bench.wait(True)", "bench.read(5)"])
def test_wrong_arguments_are_script_errors(call):
    assert go(call).result == "error"


def test_the_interpreter_agrees_with_python_itself():
    """The sample scripts are ordinary Python: run them with exec and compare on every system."""
    from falsepass import sample, systems
    from falsepass.requirements import read
    ws = sample.workspace()
    readings = {r["id"]: read(r["text"]) for r in ws["requirements"]}
    compared = 0
    for t in ws["tests"]:
        req = readings[t["requirement"]]
        family = [*systems.conforming(readings.values(), req), *systems.broken(readings.values(), req)]
        for spec in [s.spec for s in family] + list(systems.BUILDS.values()):
            scope = {}
            exec(t["script"], scope)
            fn = next(v for k, v in scope.items() if k.startswith("test_"))
            try:
                fn(Bench(spec))
                real = "pass"
            except (AssertionError, TypeError):
                real = "fail"
            assert run(parse(t["script"]), spec).result == real
            compared += 1
    assert compared > 50
