import pytest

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
