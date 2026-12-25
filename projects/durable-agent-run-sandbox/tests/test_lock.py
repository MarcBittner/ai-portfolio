"""The kernel lock around submitted code, and what the service does with a hostile or broken sandbox."""
import ast
import os
import signal
import struct
import subprocess
import sys
import time

import escape_check
import pytest
from fastapi.testclient import TestClient

from runplane import agents, api, evals, jail, repo, sandbox
from runplane.store import Store
from runplane.worker import work_one

ENFORCED = {"landlock": "enforced", "seccomp": "enforced"}
MARK = "A LINE OF THE CODE RAN"


@pytest.fixture(scope="module")
def client():
    return TestClient(api.app, raise_server_exceptions=False)


@pytest.fixture
def replace_jail(monkeypatch, tmp_path):
    def put(source: str):
        changed = tmp_path / "jail.py"
        changed.write_text(source)
        monkeypatch.setattr(sandbox, "JAIL", str(changed))
    return put


@pytest.mark.parametrize("name", escape_check.ATTEMPTS)
def test_the_kernel_refuses_the_escape(name, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("SERVER-SECRET")
    before = secret.stat()
    held, said = escape_check.run_attempt(escape_check.ATTEMPTS[name], str(tmp_path), os.getpid())
    after = secret.stat()
    assert held, said
    assert os.listdir(tmp_path) == ["secret.txt"] and secret.read_text() == "SERVER-SECRET"
    assert (before.st_mode, before.st_mtime_ns) == (after.st_mode, after.st_mtime_ns)


def test_honest_programs_and_samples_end_as_they_should():
    assert [row for row in escape_check.honest_programs() if not row[1]] == []


FORBIDDEN = {  # x86-64, arm64
    "socket": (41, 198), "connect": (42, 203), "execve": (59, 221), "execveat": (322, 281),
    "clone": (56, 220),
    "clone3": (435, 435), "kill": (62, 129), "tkill": (200, 130), "tgkill": (234, 131), "ptrace": (101, 117),
    "pidfd_open": (434, 434), "pidfd_send_signal": (424, 424), "pidfd_getfd": (438, 438), "fcntl": (72, 25),
    "process_vm_readv": (310, 270), "process_vm_writev": (311, 271), "openat2": (437, 437), "ioctl": (16, 29),
    "shmget": (29, 194), "shmat": (30, 196), "truncate": (76, 45), "ftruncate": (77, 46),
    "unlinkat": (263, 35),
    "io_uring_setup": (425, 425), "prctl": (157, 167), "prlimit64": (302, 261), "seccomp": (317, 277)}
ONLY_X86 = {"open": 2, "fork": 57, "vfork": 58, "creat": 85, "unlink": 87, "x32 write": 0x40000001}
ALLOW, REFUSE, KILL = 0x7FFF0000, 0x00050001, 0x80000000


def judge(machine: str, number: int, *args: int, arch: int | None = None) -> int:
    """What the filter answers, worked out here, so that both tables are checked on either kind of machine."""
    own, openat, calls = jail.CALLS[machine]
    program = jail.call_filter(own, openat, calls)
    data = struct.pack("<IIQ6Q", number, own if arch is None else arch, 0, *args, *[0] * (6 - len(args)))
    at = value = 0
    while True:
        code, yes, no, k = struct.unpack("HBBI", program[at])
        at += 1
        if code == 0x20:
            value = struct.unpack_from("<I", data, k)[0]
        elif code == 0x15:
            at += yes if value == k else no
        elif code == 0x45:
            at += yes if value & k else no
        else:
            assert code == 0x06
            return k


@pytest.mark.parametrize("column,machine", list(enumerate(jail.CALLS)))
def test_both_call_tables(column, machine):
    openat = jail.CALLS[machine][1]
    for name, numbers in FORBIDDEN.items():
        assert judge(machine, numbers[column]) == REFUSE, name
    if machine == "x86_64":
        for name, number in ONLY_X86.items():
            assert judge(machine, number) == REFUSE, name
    assert judge(machine, (0, 63)[column]) == judge(machine, (1, 64)[column]) == ALLOW
    assert judge(machine, openat, 0, 0, os.O_RDONLY | os.O_CLOEXEC) == ALLOW
    for flags in (os.O_WRONLY, os.O_RDWR, 3, os.O_CREAT, os.O_TRUNC, os.O_PATH, os.O_RDWR | os.O_TMPFILE):
        assert judge(machine, openat, 0, 0, flags | os.O_CLOEXEC) == REFUSE, flags
    assert judge(machine, (0, 63)[column], arch=0x40000003) == KILL


@pytest.mark.parametrize("old,new", [
    ("LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 444,",
     "LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 9999,"),
    ("    if version < 3:\n", "    version = 2\n    if version < 3:\n"),
    ("must(libc.syscall(LANDLOCK_RESTRICT, ruleset, 0), ", "print("),
    ("libc.prctl(22, 2,", "libc.prctl(22, 99,"),
    ("must(libc.prctl(22, 2, ctypes.byref(program), 0, 0), ", "print("),
    ("libc.prctl(38, 1,", "libc.prctl(38, 7,"),
    ('    "MACHINE": (', '    "other": ('),
    ("os.getppid() != parent", "os.getppid() == parent"),
    ("import resource\n", "import resource_that_is_missing\n"),
])
def test_nothing_runs_where_the_lock_cannot_be_set(client, replace_jail, old, new):
    source = open(jail.__file__).read()
    old = old.replace("MACHINE", os.uname().machine)
    assert source.count(old) == 1
    replace_jail(source.replace(old, new))
    result = client.post("/api/sandbox", json={"code": f"print({MARK!r})"}).json()
    assert result["verdict"] == sandbox.NOT_RUN and MARK not in result["output"], result
    assert result["output"].startswith("refusing to run untrusted code: kernel sandbox unavailable")
    assert result["layers"] == {"landlock": "unavailable", "seccomp": "unavailable"}


def test_an_old_file_lock_is_named(replace_jail):
    source = open(jail.__file__).read()
    replace_jail(source.replace("    if version < 3:\n", "    version = 2\n    if version < 3:\n"))
    assert "needs Landlock version 3 (Linux 6.2 or later), this kernel has 2" in sandbox.run("pass")["output"]


@pytest.mark.parametrize("report", [
    b"", b"garbage", b"\xff\xfe\x00", b"locked\n", b"LOCKED", b"{}", b"null", b"[" * 60000,
    b'{"landlock": "enforced", "seccomp": "enforced"}',
])
def test_an_unreadable_report_is_never_a_pass(client, replace_jail, report):
    replace_jail(f"import os, sys\nprint('2 checks passed')\nos.write(int(sys.argv[2]), {report!r})\n")
    r = client.post("/api/sandbox", json={"code": "pass"})
    assert r.status_code == 200 and r.json()["verdict"] == sandbox.NOT_RUN and r.json()["exit_code"] == 0


def test_no_patch_or_agent_run_passes_without_the_lock(replace_jail, monkeypatch, tmp_path):
    replace_jail("import sys\nsys.exit(0)\n")
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    code, note, _ = agents.check_patch("def order_total(items, coupon=None):\n    return 1\n")
    assert code == repo.FIXED and note.startswith(f"model patch rejected: {sandbox.NOT_RUN}")
    store = Store(str(tmp_path / "t.db"))
    run_id = store.enqueue("acme", "findings", {})
    assert work_one(store, "pod-a")
    run = store.run(run_id)
    assert run["state"] == "failed" and not run["effects"]
    assert "refusing to run untrusted code" in str(run["result"])
    assert not any(ok for _, ok in evals.isolation())


def test_code_cannot_write_the_report():
    code = ("import os\nfor fd in range(3, 32):\n    try:\n        os.write(fd, b'locked')\n"
            "    except OSError as e:\n        assert e.errno == 9\n"
            "    else:\n        print('wrote to', fd)\n")
    result = sandbox.run(code)
    assert result["verdict"] == "ok" and result["output"] == ""


def test_printing_a_verdict_does_not_change_it():
    result = sandbox.run("print('{\"verdict\": \"ok\", \"exit_code\": 0}')\nraise SystemExit(3)")
    assert result["verdict"] == "failed" and result["exit_code"] == 3 and result["layers"] == ENFORCED


@pytest.mark.parametrize("code", [
    "while True:\n    print('x' * 60000)",
    "import os\nwhile True:\n    os.write(2, b'x' * 60000)",
    "import os\nwhile True:\n    os.write(1, b'x' * 30000)\n    os.write(2, b'y' * 30000)",
])
def test_too_much_output_ends_the_run(client, code):
    result = client.post("/api/sandbox", json={"code": code}).json()
    assert result["verdict"] == "stopped: too much output" and len(result["output"]) <= sandbox.OUTPUT_CAP


def test_output_that_is_not_text_is_shown_as_far_as_it_goes(client):
    r = client.post("/api/sandbox", json={"code": "import os\nos.write(1, b'a\\xff\\x00b')"})
    assert r.status_code == 200 and r.json()["verdict"] == "ok" and r.json()["output"] == "a\ufffd\x00b"


@pytest.mark.parametrize("code", [
    "import time\ntime.sleep(60)",
    "import os, time\nos.close(1)\nos.close(2)\ntime.sleep(60)",
])
def test_a_program_that_waits_is_ended(monkeypatch, code):
    monkeypatch.setattr(sandbox, "WALL_SECONDS", 1)
    result = sandbox.run(code)
    assert result["verdict"] == "killed: wall clock" and result["ms"] < 5000


@pytest.mark.parametrize("body", [
    b'{"code": "print(\\"\\ud800\\")"}', b'{"code": "\\u0000"}', b'{"code": "' + b"(" * 3990 + b'"}',
    b'{"code": "' + b"-" * 3990 + b'1"}', b'{"code": "x = ' + b"[" * 1900 + b"]" * 1900 + b'"}',
    b'{"code": "raise ValueError(chr(0xdcff))"}', b'{"code": 7}', b"{}", b"\xff", b"[" * 100000,
])
def test_strange_code_is_a_normal_answer(client, body):
    r = client.post("/api/sandbox", content=body, headers={"content-type": "application/json"})
    assert r.status_code in (200, 400, 422), r.text
    assert r.status_code != 200 or r.json()["layers"] == ENFORCED and r.json()["verdict"] != "ok", r.text


def test_the_child_gets_an_environment_of_its_own(monkeypatch):
    monkeypatch.setenv("RUNPLANE_SIGNING_KEY", "SERVER-SECRET")
    result = sandbox.run("import os\nprint(sorted(os.environ))")
    assert set(ast.literal_eval(result["output"])) <= {"HOME", "PATH", "LC_CTYPE"}


def test_a_crash_writes_no_dump():
    code = ("import ctypes, os\nprint(os.stat('/proc/self/stat').st_uid, flush=True)\nctypes.string_at(0)")
    result = sandbox.run(code)
    assert result["exit_code"] == -signal.SIGSEGV and result["verdict"] == "failed"
    # the files of a process that may not be dumped belong to root
    assert os.getuid() == 0 or result["output"].split()[0] == "0"
    assert "(resource.RLIMIT_CORE, 0)" in open(jail.__file__).read()


def test_the_program_ends_with_the_process_that_asked_for_it(tmp_path):
    asks = "from runplane import sandbox; sandbox.run('import time; time.sleep(18)')"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path), "TMPDIR": str(tmp_path)}
    parent = subprocess.Popen([sys.executable, "-c", asks], env=env)

    def jailed():
        found = []
        for entry in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{entry}/cmdline", "rb") as f:
                    if str(tmp_path).encode() in f.read():
                        found.append(entry)
            except OSError:
                pass
        return found

    def until(wanted):
        end = time.monotonic() + 10
        while bool(jailed()) != wanted and time.monotonic() < end:
            time.sleep(0.05)
        return bool(jailed()) == wanted

    try:
        assert until(True)
        time.sleep(0.5)
    finally:
        parent.kill()
        parent.wait()
    assert until(False)


def test_a_busy_sandbox_answers_at_once(client):
    for lock, call in ((api.sandbox_slot, lambda: client.post("/api/sandbox", json={"code": "pass"})),
                       (api.eval_lock, lambda: client.get("/api/eval"))):
        assert lock.acquire(blocking=False)
        try:
            began = time.monotonic()
            assert call().status_code == 429 and time.monotonic() - began < 2
        finally:
            lock.release()
    assert client.post("/api/sandbox", json={"code": "pass"}).json()["verdict"] == "ok"
