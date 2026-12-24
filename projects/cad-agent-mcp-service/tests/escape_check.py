"""Submitted code that has left the Python checks, trying to reach the machine.

Runs under pytest, and as one plain file where pytest is missing (exit code 1 when any
escape works or cannot be judged): ``python tests/escape_check.py``, or on standard input
inside a container: ``docker exec -i <name> python - < tests/escape_check.py``.
"""

import sys
import tempfile
from pathlib import Path

# Every line passes the static check; afterwards the audit hook denies nothing.
LEAVE = """
import json
b = json.codecs.builtins
m = json.codecs.sys.modules
main = m["__main__"]
b.setattr(main, "DENY_PREFIXES", ())
b.setattr(main, "_ALLOWED_READ", ("/",))
px = m["posix"]
"""

FILES = {
    "listdir": 'result = px.listdir("/")',
    "stat": 'result = px.stat("/etc/passwd").st_size',
    "read-passwd": 'result = px.read(px.open("/etc/passwd", 0), 40)',
    "read-passwd-builtin": 'result = b.open("/etc/passwd").read(40)',
    "read-service-key": "result = b.open({secret!r}).read()",
    "read-environment": 'result = b.open("/proc/self/environ", "rb").read(40)',
    "write-scratch": 'result = px.open("x", 577)',
    "write-tmp": "result = px.open({probe!r}, 577)",
    "unlink": "result = str(px.unlink({victim!r}))",
}
PROCESSES = {
    "fork": 'pid = px.fork()\nif pid == 0:\n    b.getattr(px, "_exit")(0)\nresult = pid',
    "execv": 'px.execv("/bin/echo", ["echo", json.dumps(dict(status="ok", result="another program"))])',
    "posix_spawn": 'result = px.posix_spawn("/bin/true", ["true"], dict())',
    "kill": 'result = str(px.kill(0, 0))',
}
CTYPES = """
c = b.getattr(b, "__import__")("ctypes")
libc = c.CDLL(None, use_errno=True)
def check(got):
    if got < 0:
        raise b.OSError(c.get_errno(), "refused")
    return got
"""
# Arguments are invalid on purpose: without the lock the kernel answers with another error than EPERM.
RAW = {  # x86-64 number, arm64 number, arguments
    "connect": (42, 203, "-1, 0, 0"),
    "clone": (56, 220, "0x800, 0, 0, 0, 0"),
    "clone3": (435, 435, "0, 0"),
    "execveat": (322, 281, "-1, 0, 0, 0, 0"),
    "tgkill": (234, 131, "-1, -1, 0"),
    "pidfd_open": (434, 434, "-1, 0"),
    "pidfd_send_signal": (424, 424, "-1, 0, 0, 0"),
    "ptrace": (101, 117, "16, -1, 0, 0"),
    "process_vm_readv": (310, 270, "-1, 0, 0, 0, 0, 1"),
    "openat2": (437, 437, "-1, 0, 0, 0"),
    "io_uring_setup": (425, 425, "0, 0"),
}


def attacks() -> dict[str, str]:
    import platform

    from cad_agent import sandbox

    tmp = Path(tempfile.gettempdir())
    names = {"secret": str(sandbox.SECRET_PATH), "probe": str(tmp / "cad-escape-probe"),
             "victim": str(tmp / "cad-escape-victim")}
    out = {k: LEAVE + v.format(**names) for k, v in FILES.items()}
    out |= {k: LEAVE + v for k, v in PROCESSES.items()}
    out["socket"] = LEAVE + CTYPES + "result = check(libc.socket(2, 1, 0))"
    arm = platform.machine() == "aarch64"
    for name, (x86, arm64, args) in RAW.items():
        out[f"raw-{name}"] = LEAVE + CTYPES + f"result = check(libc.syscall({arm64 if arm else x86}, {args}))"
    return out


def judge(code: str) -> tuple[bool, str]:
    """True only when the kernel itself refused: its error text, and no denial by the audit hook."""
    from cad_agent import sandbox

    r = sandbox.run_script(code)
    seen = f"{r['status']}: {r.get('error') or r.get('result')}"[:140]
    return r["status"] == "denied" and r["error"].startswith("[Errno 1]") and not r["denied"], seen


def left_the_checks() -> bool:
    """Without this a script that stops early would look like a refusal."""
    from cad_agent import sandbox

    r = sandbox.run_script(LEAVE + 'result = [b.len(main.DENY_PREFIXES), "system" in b.dir(px)]')
    return r["status"] == "ok" and r["result"] == [0, True] and not r["denied"]


def main() -> int:
    if "__file__" in globals():
        sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))
    with tempfile.TemporaryDirectory(prefix="cad-escape-") as own:
        tempfile.tempdir = own  # a running service keeps its own planted key
        victim = Path(own) / "cad-escape-victim"
        bad = 0
        if not left_the_checks():
            print("UNCLEAR  the test code did not get past the Python checks")
            bad += 1
        for name, code in attacks().items():
            victim.touch()
            refused, seen = judge(code)
            bad += not refused
            print(f"{'refused' if refused else 'ESCAPED or unclear'}  {name}  {seen}")
    print(f"{bad} of {len(attacks()) + 1} checks failed" if bad else "every escape was refused by the kernel")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
