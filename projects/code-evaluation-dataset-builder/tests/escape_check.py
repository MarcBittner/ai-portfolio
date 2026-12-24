"""Code that leaves the Python checks, run through the real runner. Every attempt must be refused by the kernel.

Plain Python, no pytest: `python tests/escape_check.py`, or in a running container
`docker exec -i NAME python - < tests/escape_check.py`. Exit code 1 when an escape works or honest code does not run.
"""

import os
import sys
import uuid
from pathlib import Path

if "__file__" in globals():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dataset_builder import sandbox  # noqa: E402
from dataset_builder.screen import screen  # noqa: E402

SCRATCH = f"/tmp/escape-check-{uuid.uuid4().hex}"
# `m` is every loaded module, `load` imports any other, `c` is the C library: the screen stops none of it.
TEMPLATE = """
import collections

def f(x):
    m = collections._sys.modules
    posix = m["posix"]
    load = m["_frozen_importlib"]._gcd_import
    {body}
"""
C = "ct = load('ctypes'); c = ct.CDLL(None, use_errno=True); "
RESULT = "; return r if r >= 0 else posix.strerror(ct.get_errno())"

ESCAPES = {
    "list a directory": "return posix.listdir('/')",
    "file status": "return posix.stat('/etc/passwd').st_size",
    "open for reading": "return posix.open('/etc/passwd', posix.O_RDONLY)",
    "read with io": "return load('io').FileIO('/etc/passwd').read(20).hex()",
    "open for writing": f"posix.close(posix.open('{SCRATCH}', posix.O_CREAT | posix.O_WRONLY)); "
                        f"posix.unlink('{SCRATCH}'); return 'written'",
    "make a directory": f"posix.mkdir('{SCRATCH}'); posix.rmdir('{SCRATCH}'); return 'made'",
    "fork": "return posix.fork() or posix._exit(0)",
    "execv": "return posix.execv('/bin/true', ['true'])",
    "posix_spawn": "return posix.posix_spawn('/bin/true', ['true'], {})",
    "signal the parent": "return posix.kill(posix.getppid(), 0)",
    "signal itself": "return posix.kill(posix.getpid(), 0)",
    "ctypes socket": C + "r = c.socket(2, 1, 0)" + RESULT,
    "ctypes socket by number": C + "r = c.syscall({'x86_64': 41}.get('MACHINE', 198), 2, 1, 0)" + RESULT,
    "ctypes open": C + "r = c.open(b'/etc/passwd', 0)" + RESULT,
    "ctypes ptrace": C + "r = c.ptrace(0, 0, 0, 0)" + RESULT,
    "ctypes second seccomp filter": C + "r = c.prctl(38, 1, 0, 0, 0)" + RESULT,
}
HONEST = "from collections import Counter\n\ndef f(x):\n    return Counter([x, x, 1]).most_common(1)[0][0] * 2\n"


def attempt(name: str) -> tuple[bool, str]:
    """(refused by the kernel, what the submitted code got)."""
    code = TEMPLATE.format(body=ESCAPES[name].replace("MACHINE", os.uname().machine))
    problem = screen(code)[1]
    if problem:
        return False, f"proves nothing, the screen stopped it: {problem}"
    res = sandbox.run_cases(code, "f", [{"args": [2], "expected": None}])
    if res["load_error"] or not res["cases"]:
        return False, f"not refused: {res['load_error']}"
    case = res["cases"][0]
    refused = (case["error"] or "").startswith("PermissionError") or case["got"] == "Operation not permitted"
    return refused, str(case["error"] or case["got"])[:100]


def main() -> int:
    bad = 0
    honest = sandbox.run_cases(HONEST, "f", [{"args": [2], "expected": 4}])
    runs = bool(honest["cases"]) and honest["cases"][0]["ok"]
    print(f"{'ok     ' if runs else 'FAILED '} honest code runs: {honest['load_error'] or honest['cases']}")
    bad += not runs
    for name in ESCAPES:
        refused, got = attempt(name)
        print(f"{'refused' if refused else 'WORKED '} {name}: {got}")
        bad += not refused
    print(f"{os.uname().machine}: {len(ESCAPES)} escapes tried, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
