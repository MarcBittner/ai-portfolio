"""Child process: runs one program against a list of cases and prints JSON. Stdlib only.

Input (stdin JSON): code, fn, modules (importable by the program), cases [{args, expected?}], ref_code?, case_timeout.
A case without ``expected`` takes its expected value from ``ref_code`` (differential test).

Before the first submitted line runs, the process gives up every system call but the ten in ``CALLS`` (seccomp
allow-list, cannot be undone). The kernel then refuses files, network, programs and processes, whatever the code finds
inside Python. Where the lock cannot be set, nothing runs. The answer goes out over a descriptor of its own; what the
program prints is dropped.
"""

import builtins
import codecs
import contextlib
import copy
import ctypes
import json
import os
import resource
import signal
import struct
import sys
import time

BLOCKED = {"open", "exec", "eval", "compile", "input", "breakpoint", "help", "exit", "quit"}
# Loaded by Python itself on first use: \N{...} in a string, warnings, weakref.finalize, codecs.
LAZY_MODULES = ("unicodedata", "linecache", "atexit")
LAZY_CODECS = ("ascii", "latin-1", "cp1252", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be",
               "utf-32", "utf-32-le", "utf-32-be")
# write, mmap, munmap, brk, rt_sigreturn, mremap, setitimer, futex, clock_gettime, exit_group
CALLS = {
    "x86_64": (0xC000003E, (1, 9, 11, 12, 15, 25, 38, 202, 228, 231)),
    "aarch64": (0xC00000B7, (64, 222, 215, 214, 139, 216, 103, 98, 113, 94)),
}
PR_SET_DUMPABLE, PR_SET_NO_NEW_PRIVS, PR_SET_SECCOMP, SECCOMP_MODE_FILTER = 4, 38, 22, 2
MEMORY_BYTES = 192 << 20
ANSWER_BUDGET = 950_000  # the parent stops reading at 1 MB
BPF_LOAD, BPF_JUMP_IF_EQUAL, BPF_RETURN = 0x20, 0x15, 0x06
KILL, REFUSE_WITH_EPERM, ALLOW = 0x80000000, 0x00050001, 0x7FFF0000


class Program(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]


class CaseTimeout(BaseException):
    pass


def _alarm(signum, frame):
    raise CaseTimeout()


def _op(code: int, if_true: int, if_false: int, k: int) -> bytes:
    return struct.pack("HBBI", code, if_true, if_false, k)


def lock_down() -> None:
    if sys.platform != "linux" or os.uname().machine not in CALLS:
        raise OSError("the sandbox needs Linux on x86-64 or arm64")
    arch, allowed = CALLS[os.uname().machine]
    rules = [_op(BPF_LOAD, 0, 0, 4), _op(BPF_JUMP_IF_EQUAL, 1, 0, arch), _op(BPF_RETURN, 0, 0, KILL),
             _op(BPF_LOAD, 0, 0, 0)]
    rules += [_op(BPF_JUMP_IF_EQUAL, len(allowed) - i, 0, nr) for i, nr in enumerate(allowed)]
    rules += [_op(BPF_RETURN, 0, 0, REFUSE_WITH_EPERM), _op(BPF_RETURN, 0, 0, ALLOW)]
    libc = ctypes.CDLL(None, use_errno=True)
    prog = Program(len(rules), b"".join(rules))
    if (libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) or libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
            or libc.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.byref(prog), 0, 0)):
        raise OSError(ctypes.get_errno(), "the sandbox could not be locked")
    try:
        os.close(os.open("/", os.O_RDONLY))
    except PermissionError:
        return
    raise OSError("the sandbox is not locked")


def _preload(modules: list[str]) -> None:
    """Nothing can be read from disk after the lock."""
    for name in (*modules, "collections.abc", *LAZY_MODULES):
        __import__(name)
    for name in LAZY_CODECS:
        codecs.lookup(name)


def _namespace() -> dict:
    safe = {k: v for k, v in vars(builtins).items() if k not in BLOCKED}
    return {"__builtins__": safe, "__name__": "attempt"}


def _norm(value):
    return json.loads(json.dumps(value))


def _load(code: str, fn: str, name: str = "attempt"):
    module = type(sys)(name)
    ns = vars(module)
    ns.update(_namespace(), __name__=name)
    sys.modules[name] = module  # dataclasses look their module up here to resolve quoted annotations
    exec(compile(code, "<attempt>", "exec"), ns)  # noqa: S102 - screened upstream, rlimited, locked
    return ns[fn]


def _fit(rec: dict, budget: int) -> int:
    """Shortens the values of a case that would push the answer over the parent's limit; returns what is left."""
    keys = [k for k in ("got", "expected") if rec[k] is not None]
    texts = {k: json.dumps(rec[k], separators=(",", ":")) for k in keys}
    size = sum(map(len, texts.values()))
    if size > budget:
        for k in keys:
            rec[k] = None if rec["ok"] else f"{texts[k][:1000]}… ({len(texts[k])} characters)"
        size = 0 if rec["ok"] else 2100 * len(keys)
    return budget - size


def _send(answer: int, out: dict) -> None:
    """Writes the answer and ends at once, so nothing the program left behind runs afterwards."""
    data = json.dumps(out, separators=(",", ":")).encode()
    while data:
        data = data[os.write(answer, data):]
    os._exit(0)


def main() -> None:
    req = json.load(sys.stdin)
    with contextlib.suppress(OSError), open("/proc/self/oom_score_adj", "w") as f:
        f.write("1000")  # when the container runs out of memory, this process goes and not the server
    answer = os.dup(1)
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    signal.signal(signal.SIGALRM, _alarm)
    out: dict = {"load_error": None, "not_run": False, "cases": []}
    try:
        _preload(req["modules"])
        lock_down()
    except Exception as exc:  # noqa: BLE001
        _send(answer, {**out, "load_error": f"not run: {exc}", "not_run": True})
    try:
        func = _load(req["code"], req["fn"])
        ref = _load(req["ref_code"], req["fn"], "reference") if req.get("ref_code") else None
    except BaseException as exc:  # noqa: BLE001
        out["load_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        _send(answer, out)
    budget = ANSWER_BUDGET
    for case in req["cases"]:
        rec: dict = {"ok": False, "error": None, "got": None, "expected": None, "ms": 0}
        try:
            expected = case["expected"] if "expected" in case else _norm(ref(*copy.deepcopy(case["args"])))
            rec["expected"] = expected
            signal.setitimer(signal.ITIMER_REAL, req.get("case_timeout", 2.0))
            t0 = time.perf_counter()
            try:
                got = _norm(func(*copy.deepcopy(case["args"])))
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            rec["ms"] = round((time.perf_counter() - t0) * 1000, 1)
            rec["got"] = got
            rec["ok"] = got == expected
        except CaseTimeout:
            rec["error"] = "Timeout"
        except MemoryError:
            rec["error"] = "MemoryError"
        except Exception as exc:  # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        budget = _fit(rec, budget)
        out["cases"].append(rec)
    _send(answer, out)


main()
