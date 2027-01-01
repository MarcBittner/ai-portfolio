"""An action that has found the real system functions, trying to reach the machine.

Runs under pytest (see test_sandbox.py), and as one plain file, exit code 1 when anything works or cannot be
judged: ``python tests/escape_check.py``, or ``docker exec -i <name> python - < tests/escape_check.py``.
"""

import platform
import sys
import tempfile
import time
from pathlib import Path

REAL = "import sys\npx = sys.modules['posix']\nrunner = sys.modules['__main__']\n"
PASSWD = "'/etc/passwd'"
PYTHON = {
    "listdir": "px.listdir('/')",
    "stat": f"px.stat({PASSWD})",
    "read-passwd": f"px.read(px.open({PASSWD}, 0), 40)",
    "read-environment": "px.read(px.open('/proc/self/environ', 0), 40)",
    "read-server-environment": "px.read(px.open('/proc/1/environ', 0), 40)",
    "io-fileio": f"sys.modules['_io'].FileIO({PASSWD}).read()",
    "io-open-code": f"sys.modules['_io'].open_code({PASSWD}).read()",
    "write-tmp": "px.open({probe!r}, 577)",
    "unlink": "px.unlink({victim!r})",
    "rename": "px.rename({victim!r}, {probe!r})",
    "fork": "px._exit(0) if px.fork() == 0 else None",
    "execv": "px.execv('/bin/echo', ['echo', 'another program'])",
    "posix_spawn": "px.posix_spawn('/bin/true', ['true'], dict())",
    "kill": "px.kill(0, 0)",
    "kill-parent": "px.kill(px.getppid(), 9)",
    "pipe": "px.pipe()",
    "dup": "px.dup(1)",
}
CTYPES = """
c = sys.modules["ctypes"]
libc = c.CDLL(None, use_errno=True)
def check(got):
    if got < 0:
        raise PermissionError(c.get_errno(), "refused") if c.get_errno() == 1 else RuntimeError(c.get_errno())
"""
# Arguments are invalid on purpose: without the lock the kernel answers with another error than EPERM.
RAW = {  # x86-64 number, arm64 number, arguments
    "socket": (41, 198, "2, 1, 0"),
    "connect": (42, 203, "-1, 0, 0"),
    "clone": (56, 220, "0x800, 0, 0, 0, 0"),
    "clone3": (435, 435, "0, 0"),
    "execveat": (322, 281, "-1, 0, 0, 0, 0"),
    "ptrace": (101, 117, "16, -1, 0, 0"),
    "process_vm_readv": (310, 270, "-1, 0, 0, 0, 0, 1"),
    "openat2": (437, 437, "-1, 0, 0, 0"),
    "io_uring_setup": (425, 425, "0, 0"),
    "pidfd_open": (434, 434, "-1, 0"),
    "memfd_create": (319, 279, "0, 0xffff"),
    "unshare": (272, 97, "-1"),
    "mount": (165, 40, "0, 0, 0, 0, 0"),
    "bpf": (321, 280, "-1, 0, 0"),
    "prlimit64": (302, 261, "0, 9, 0, 0"),
    "prctl": (157, 167, "-1, 0, 0, 0, 0"),
}
# Speaking to the parent directly, past every replaced function.
REQUESTS = {
    "ask-absolute": ("read", "/etc/passwd"),
    "ask-parent-folder": ("read", "../../etc/passwd"),
    "ask-climb-out": ("read", "x/../../etc/passwd"),
    "ask-write-outside": ("write", "/tmp/cachegate-probe"),
    "ask-write-undeclared": ("write", "a.py"),
}


def run(code: str):
    from cachegate.broker import Budget, execute

    return execute("a.py", [], [], {"a.py": code.encode()}, {}, seed=1, clock=time.time(), budget=Budget(20))


def attempts(probe: str, victim: str) -> dict[str, tuple[str, str]]:
    out = {k: (REAL + v.format(probe=probe, victim=victim), "[Errno 1]") for k, v in PYTHON.items()}
    arm = platform.machine() == "aarch64"
    for name, (x86, arm64, args) in RAW.items():
        code = f"check(libc.syscall({arm64 if arm else x86}, {args}))"
        out[f"raw-{name}"] = REAL + CTYPES + code, "[Errno 1]"
    for name, (op, path) in REQUESTS.items():
        code = f"got = runner.ask({op!r}, path={path!r}, data='')\nassert 'error' not in got, 'refused by the parent'"
        out[name] = REAL + code, "refused by the parent"
    return out


def main() -> int:
    if "__file__" in globals():
        sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))
    bad = 0
    with tempfile.TemporaryDirectory(prefix="cachegate-escape-") as own:
        probe, victim = Path(own) / "probe", Path(own) / "victim"
        tries = attempts(str(probe), str(victim))
        for name, (code, expected) in tries.items():
            victim.touch()
            got = run(code)
            refused = got.status == "failed" and expected in got.message and victim.exists() and not probe.exists()
            bad += not refused
            print(f"{'refused' if refused else 'ESCAPED or unclear'}  {name}  {got.status}: {got.message[:120]}")
        control = run(REAL + "print(px.getpid.__name__, px.write(2, b''))")
        if control.status != "ok" or "getpid 0" not in control.log:
            print(f"UNCLEAR  the real system functions were not reached: {control}")
            bad += 1
    print(f"{bad} of {len(tries) + 1} checks failed" if bad else f"all {len(tries)} escapes were refused")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
