"""Runs one submission. Before any submitted line runs, the process gives up every system call but the few that
computing needs (seccomp allow-list, cannot be undone). Files, network, new programs and other processes are refused by the
kernel, whatever the code finds inside Python. Where the lock cannot be set, nothing runs."""
import builtins
import ctypes
import json
import os
import platform
import resource
import struct
import sys
import time

ALLOWED = {"decimal", "collections", "itertools", "math", "typing", "dataclasses", "functools", "operator"}
SAFE = ["abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int", "isinstance", "len", "list", "map", "max", "min", "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip", "Exception", "ValueError", "KeyError", "TypeError", "print", "__build_class__"]
# read, write, brk, mmap, munmap, mremap, madvise, exit, exit_group, rt_sigreturn, clock_gettime, getrandom
CALLS = {
    "x86_64": (0xC000003E, [0, 1, 12, 9, 11, 25, 28, 60, 231, 15, 228, 318]),
    "aarch64": (0xC00000B7, [63, 64, 214, 222, 215, 216, 233, 93, 94, 139, 113, 278]),
}


class Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]


def lock_down():
    if sys.platform != "linux" or platform.machine() not in CALLS:
        raise OSError("the sandbox needs Linux on x86-64 or arm64")
    arch, allowed = CALLS[platform.machine()]
    n = len(allowed)
    op = lambda code, jt, jf, k: struct.pack("HBBI", code, jt, jf, k)  # noqa: E731
    rules = [op(0x20, 0, 0, 4), op(0x15, 1, 0, arch), op(0x06, 0, 0, 0x80000000), op(0x20, 0, 0, 0)]
    rules += [op(0x15, n - i, 0, nr) for i, nr in enumerate(allowed)]
    rules += [op(0x06, 0, 0, 0x00050001), op(0x06, 0, 0, 0x7FFF0000)]  # refused with EPERM; allowed
    libc = ctypes.CDLL(None, use_errno=True)
    prog = Prog(len(rules), b"".join(rules))
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(prog), 0, 0):
        raise OSError(ctypes.get_errno(), "the sandbox could not be locked")
    try:
        os.close(os.open("/", os.O_RDONLY))
    except PermissionError:
        return
    raise OSError("the sandbox is not locked")


def guarded_import(name, *a, **k):
    if name.split(".")[0] not in ALLOWED:
        raise ImportError(f"import of {name} is not permitted")
    return builtins.__import__(name, *a, **k)


def main():
    resource.setrlimit(resource.RLIMIT_AS, (256 * 2**20, 256 * 2**20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    job = json.load(sys.stdin)
    for name in [*sorted(ALLOWED), "collections.abc"]:
        __import__(name)  # nothing can be loaded from disk later
    env = {"__builtins__": {**{n: getattr(builtins, n) for n in SAFE}, "__import__": guarded_import, "print": lambda *a, **k: None}, "__name__": "candidate"}
    out = {}
    try:
        lock_down()
    except OSError as ex:
        print(json.dumps({"load_error": f"not run: {ex}"}))
        return
    try:
        exec(compile(job["code"], "candidate.py", "exec"), env)
        fn = env["build_pnl"]
    except BaseException as ex:
        print(json.dumps({"load_error": f"{type(ex).__name__}: {ex}"}))
        return
    for case in job["cases"]:
        t0 = time.perf_counter()
        try:
            res = fn(case["entries"], case["tenant"])
            out[case["name"]] = {"result": res, "secs": time.perf_counter() - t0}
        except BaseException as ex:
            out[case["name"]] = {"error": f"{type(ex).__name__}: {ex}", "secs": time.perf_counter() - t0}
    print(json.dumps({"cases": out}))


main()
