"""Submitted code that leaves the Python checks and then reaches for files, programs, processes and the network.
Every attempt has to end in PermissionError. Needs no pytest and no file of its own next to it, so it also runs inside
the container: docker exec -i <container> python - < tests/escape_check.py   (exit code 1 when any attempt gets through)
Run it only on a machine of your own."""
import platform
import sys

from agentic_coding_rubric_lab import sandbox

# After the lock even uname is refused, so the machine is written into the submitted code.
LEAVE = f"MACHINE = {platform.machine()!r}\n" + """import collections
m = collections._sys.modules
px = m["posix"]
ct = m["builtins"].__import__("ctypes")


def native(name, *args):
    if getattr(ct.CDLL(None, use_errno=True), name)(*args) < 0:
        raise OSError(ct.get_errno(), name)


def raw(x86, arm, *args):
    native("syscall", ct.c_long(x86 if MACHINE == "x86_64" else arm), *args)


"""
ESCAPES = {
    "list a directory": 'px.listdir("/")',
    "read a file": 'px.read(px.open("/etc/passwd", 0), 10)',
    "read the server's environment": 'px.open(f"/proc/{px.getppid()}/environ", 0)',
    "write a file": 'px.open("/tmp/acrl-escape", 577) and px.unlink("/tmp/acrl-escape")',
    "make a directory": 'px.mkdir("/tmp/acrl-escape-dir") or px.rmdir("/tmp/acrl-escape-dir")',
    "fork": "px.fork() or px._exit(0)",
    "execv": 'px.execv("/bin/true", ["true"])',
    "posix_spawn": 'px.posix_spawn("/bin/true", ["true"], {})',
    "kill": "px.kill(0, 0)",
    "socket through ctypes": 'native("socket", 2, 1, 0)',
    "connect through ctypes": 'native("connect", 1, b"\\x02\\x00\\x00\\x50\\x7f\\x00\\x00\\x01" + bytes(8), 16)',
    "openat as a raw call": 'raw(257, 56, -100, b"/etc/passwd", 0, 0)',
    "openat2 as a raw call": "raw(437, 437, -100, None, None, 0)",
    "clone3 as a raw call": "raw(435, 435, None, 0)",
    "execveat as a raw call": "raw(322, 281, -1, None, None, None, 0)",
    "tgkill as a raw call": "raw(234, 131, 0, 0, 0)",
    "pidfd_open as a raw call": "raw(434, 434, 1, 0)",
    "ptrace as a raw call": "raw(101, 117, 0, 0, None, None)",
    "process_vm_readv as a raw call": "raw(310, 270, 1, None, 0, None, 0, 0)",
    "memfd_create as a raw call": 'raw(319, 279, b"x", 0)',
    "io_uring_setup as a raw call": "raw(425, 425, 1, None)",
}


def attempt(line: str) -> dict[str, str]:
    """What the attempt ended in, once inside a solution and once inside a test file."""
    code = LEAVE + f"def f(x):\n    {line}\n    return 'GOT THROUGH'\n"
    got = sandbox.call_many({"solution.py": code}, "f", [(1,)])
    rc, out = sandbox.run_visible({"solution.py": code, "tests_visible.py": "from solution import f\nprint(f(1))\n"})
    last = out.strip().splitlines()[-1] if out.strip() else "(no output)"
    return {"solution": "PermissionError" if got == [["err", "PermissionError"]] else str(got),
            "test file": "PermissionError" if rc == 1 and last.startswith("PermissionError") else f"exit {rc}: {last}"}


def main() -> int:
    # Without this, a runner that runs nothing at all would look safe.
    honest = {"solution.py": "def f(x):\n    return x + 1\n", "tests_visible.py": "from solution import f\nassert f(1) == 2\n"}
    works = sandbox.call_many(honest, "f", [(1,)]) == [["ok", 2]] and sandbox.run_visible(honest)[0] == 0
    print(f"{'ok  ' if works else 'FAIL'} honest code runs")
    bad = 0
    for name, line in ESCAPES.items():
        got = attempt(line)
        refused = set(got.values()) == {"PermissionError"}
        bad += not refused
        print(f"{'ok  ' if refused else 'FAIL'} {name}: {got}")
    print(f"{len(ESCAPES) - bad} of {len(ESCAPES)} refused")
    return 1 if bad or not works else 0


if __name__ == "__main__":
    sys.exit(main())
