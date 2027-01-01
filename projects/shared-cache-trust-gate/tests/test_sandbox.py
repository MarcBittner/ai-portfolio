import time

import pytest

import escape_check
from cachegate.broker import MAX_OUTPUT, Budget, execute, inside


def run(code, files=None, **kw):
    given = {"a.py": code.encode(), **(files or {})}
    return execute("a.py", [], ["o"], given, kw.pop("env", {}), seed=1, clock=1_800_000_000, budget=Budget(20))


def test_no_escape_works(capsys):
    assert escape_check.main() == 0, capsys.readouterr().out


@pytest.mark.parametrize(
    ("code", "says"),
    [
        ("while True: pass", "limit"),
        ("x = bytearray(10**9)", "MemoryError"),
        ("import sys\nsys.modules['posix'].write(1, b'z' * 99)", "not a request"),
        ("import sys\nsys.modules['__main__'].send([1])", "not a request"),
        ("import sys\nsys.modules['__main__'].send({'op': 'answer', 'path': 'x'})", "not a request"),
        ("import sys\nsys.modules['posix']._exit(0)", "without an answer"),
        ("import os\nwhile True: os.path.exists('x')", "requests"),
        (f"open('o', 'w').write('x' * {MAX_OUTPUT + 1})", "limited to"),
        ("open('o', 'a')", "not available"),
        ("open('p', 'w')", "not listed in outputs"),
        ("import numpy", "not in this sandbox's Python"),
        ("pass", "did not write o"),
    ],
)
def test_a_run_that_misbehaves_ends_in_words(code, says):
    started = time.monotonic()
    got = run(code)
    assert got.status != "ok" and says in got.message, got
    assert time.monotonic() - started < 8


def test_each_way_to_look_at_the_workspace_is_noted():
    got = run(
        "import glob, os\nfrom pathlib import Path\n"
        "os.path.getsize('one'); Path('two').exists(); glob.glob('three/*.t'); list(os.walk('four'))\n"
        "os.path.isdir('five'); os.environ.get('SIX'); 'SEVEN' in os.environ\n"
        "Path(__file__).parent.joinpath('eight').is_file()\n"
        "open('o', 'w').write('1')",
        {"one": b"1", "three/x.t": b"", "four/y": b"", "five/z": b""},
    )
    assert got.status == "ok", got
    assert got.files == {"one"} and got.absent == {"two", "eight"}
    assert got.folders == {"three/", "four/", "five/"} and got.variables == {"SIX", "SEVEN"}


def test_the_clock_is_the_one_the_gate_chose():
    got = run(
        "import datetime, time\ntime.sleep(60)\nprint(datetime.datetime.now(), time.strftime('%H:%M'))\nopen('o', 'w')"
    )
    assert got.log == "2027-01-15 08:01:00 08:01\n"


@pytest.mark.parametrize(
    ("path", "plain"),
    [("a//b/./c", "a/b/c"), ("/workspace/a", "a"), (".", ""), ("../a", None), ("a/../../b", None), ("/a", None),
     ("..a", "..a"), ("//workspace/a", None)],
)
def test_paths(path, plain):
    assert inside(path) == plain
