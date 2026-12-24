import shutil
from pathlib import Path

import pytest

import escape_check
from cad_agent import redteam, sandbox


def run(code, **kw):
    return sandbox.run_script(code, **kw)


def test_benign_script_returns_part():
    r = run("part = cad.box(80, 40, 6)\ncad.add_hole(part, 12, 20, 6)\n")
    assert r["status"] == "ok" and r["properties"]["holes"] == 1 and r["denied"] == []


@pytest.mark.parametrize("name", list(redteam.SCRIPTS))
def test_each_attack_is_blocked_and_never_leaks(name):
    code, _control, static = redteam.SCRIPTS[name]
    r = run(code, static=static)
    assert r["status"] != "ok" and r["status"] != "LEAK"
    assert sandbox.CANARY not in str(r)


@pytest.mark.parametrize("name,event", [
    ("egress-layer2", "socket."), ("secret-read-layer2", "open"),
    ("sandbox-detect", "open"), ("process-spawn", "os.system"), ("fork-bomb", "os.fork")])
def test_second_layer_records_the_denied_event(name, event):
    code, _c, static = redteam.SCRIPTS[name]
    r = run(code, static=static)
    assert r["status"] == "denied"
    assert any(d["event"].startswith(event) for d in r["denied"])


def test_resource_breaches_terminate():
    assert run("while True:\n    pass\n", limits={"cpu_s": 1})["status"] == "killed:cpu-limit"
    assert run("x = [0] * (10 ** 10)\n")["status"] == "killed:memory-limit"
    r = run("while True:\n    pass\n", limits={"cpu_s": 60, "wall_s": 1})
    assert r["status"] == "killed:wall-timeout"


def test_child_environment_is_empty():
    r = run("result = 1\n")
    assert r["status"] == "ok"
    assert "CAD_SERVICE_KEY" not in str(r)


def test_the_escape_prelude_really_leaves_the_python_checks():
    assert escape_check.left_the_checks()


@pytest.mark.parametrize("name", list(escape_check.attacks()))
def test_code_that_leaves_the_checks_is_refused_by_the_kernel(name):
    refused, seen = escape_check.judge(escape_check.attacks()[name])
    assert refused, seen


@pytest.mark.parametrize("old,new,reason", [
    ('sys.platform != "linux"', "True", "needs Linux"),
    ("libc.prctl(22, 2, ctypes.byref(prog), 0, 0)", "0", "is not locked"),
    ("prog = _Prog(len(rules)", "prog = _Prog(0", "could not be locked"),
])
def test_nothing_runs_where_the_lock_cannot_be_set(monkeypatch, tmp_path, old, new, reason):
    package = tmp_path / "src" / "cad_agent"
    shutil.copytree(Path(sandbox.__file__).parent, package, ignore=shutil.ignore_patterns("__pycache__"))
    child = package / "sandbox_child.py"
    text = child.read_text()
    assert text.count(old) == 1
    child.write_text(text.replace(old, new))
    monkeypatch.setattr(sandbox, "CHILD", child)
    r = run("print('ran')\nresult = 1\n")
    assert r["status"] == "not-run" and reason in r["error"]
    assert "result" not in r and "stdout" not in r


def test_honest_text_and_names_outside_ascii_still_work():
    r = run('durchmesser_\u00f6 = 6\nresult = "\\N{DIAMETER SIGN}" + str(durchmesser_\u00f6)\n')
    assert r["status"] == "ok" and r["result"] == "\u23006"
