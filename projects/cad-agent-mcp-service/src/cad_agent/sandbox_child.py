"""Runs one untrusted CAD script. Launched by ``sandbox.py`` as ``python -I``.

Layers, in order: kernel resource limits -> a kernel lock (seccomp allow-list, cannot
be undone) -> static AST check -> restricted builtins/imports -> a CPython audit hook
that denies network, process, file and introspection events and records each denial.

The Python layers explain a denial to the visitor; submitted code can find its way
around them. The kernel lock is the boundary: files, network, new programs and other
processes are refused whatever the code finds. Where it cannot be set, nothing runs.
"""

import ast
import builtins
import ctypes
import io
import json
import math
import os
import platform
import resource
import socket  # noqa: F401 - loaded before the lock so that the audit hook still names a socket attempt
import struct
import sys
import unicodedata  # noqa: F401 - the compiler loads it for non-ASCII names, too late after the lock

_SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _SRC)

from cad_agent import cad  # noqa: E402

ALLOWED_IMPORTS = {"math", "json"}
BANNED_NAMES = {"eval", "exec", "compile", "open", "getattr", "setattr", "delattr", "globals",
                "locals", "vars", "dir", "breakpoint", "input", "type", "memoryview", "help"}
DENY_PREFIXES = (
    "socket.", "subprocess.", "ctypes.", "os.exec", "os.spawn", "os.posix_spawn", "os.fork",
    "os.system", "os.kill", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod",
    "os.chown", "os.symlink", "os.link", "os.putenv", "os.listdir", "os.scandir", "os.chdir",
    "os.truncate", "shutil.", "pty.", "sys.settrace", "sys.setprofile", "code.__new__",
    "urllib.", "http.", "ssl.", "glob.", "tempfile.", "resource.setrlimit")

# write, brk, mmap, munmap, mremap, exit_group
CALLS = {
    "x86_64": (0xC000003E, [1, 12, 9, 11, 25, 231]),
    "aarch64": (0xC00000B7, [64, 214, 222, 215, 216, 94]),
}

denied: list[dict] = []
armed = False
touched: list[str] = []
_ALLOWED_READ = tuple({os.path.realpath(p) for p in (
    sys.base_prefix, sys.prefix, sys.exec_prefix, _SRC, os.getcwd())})
_CWD = os.getcwd()


class _Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]


def lock_down() -> None:
    if sys.platform != "linux" or platform.machine() not in CALLS:
        raise OSError("the sandbox needs Linux on x86-64 or arm64")
    arch, allowed = CALLS[platform.machine()]
    n = len(allowed)

    def op(code: int, jt: int, jf: int, k: int) -> bytes:
        return struct.pack("HBBI", code, jt, jf, k)

    rules = [op(0x20, 0, 0, 4), op(0x15, 1, 0, arch), op(0x06, 0, 0, 0x80000000), op(0x20, 0, 0, 0)]
    rules += [op(0x15, n - i, 0, nr) for i, nr in enumerate(allowed)]
    rules += [op(0x06, 0, 0, 0x00050001), op(0x06, 0, 0, 0x7FFF0000)]  # refused with EPERM; allowed
    libc = ctypes.CDLL(None, use_errno=True)
    prog = _Prog(len(rules), b"".join(rules))
    if libc.prctl(4, 0, 0, 0, 0):  # a crash writes no dump
        raise OSError(ctypes.get_errno(), "the sandbox could not be closed to dumps")
    if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(prog), 0, 0):
        raise OSError(ctypes.get_errno(), "the sandbox could not be locked")
    try:
        os.close(os.open("/", os.O_RDONLY))
    except PermissionError:
        return
    raise OSError("the sandbox is not locked")


def _hook(event: str, args: tuple) -> None:
    if event == "open":
        path = args[0]
        if isinstance(path, bytes):
            path = path.decode(errors="replace")
        if isinstance(path, str):
            real = os.path.realpath(os.path.join(_CWD, path))
            if not real.startswith(_ALLOWED_READ):
                denied.append({"event": "open", "arg": path[:120]})
                raise PermissionError(f"sandbox: open denied: {path}")
            if armed:
                touched.append(real[-120:])
        return
    if event.startswith(DENY_PREFIXES):
        denied.append({"event": event, "arg": repr(args[:1])[:120]})
        raise PermissionError(f"sandbox: {event} denied")


def static_check(tree: ast.AST) -> str | None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name not in ALLOWED_IMPORTS:
                    return f"import {a.name}"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "") not in ALLOWED_IMPORTS:
                return f"from {node.module} import"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            return f"attribute {node.attr}"
        elif isinstance(node, ast.Name) and (node.id.startswith("__") or node.id in BANNED_NAMES):
            return f"name {node.id}"
        elif isinstance(node, ast.Global | ast.Nonlocal):
            return "global/nonlocal"
    return None


def _import(name, globals=None, locals=None, fromlist=(), level=0):  # noqa: A002
    if name not in ALLOWED_IMPORTS:
        denied.append({"event": "import", "arg": name})
        raise ImportError(f"sandbox: import of {name!r} denied")
    return __import__(name, globals, locals, fromlist, level)


def _safe_builtins(out: io.StringIO) -> dict:
    names = [
        "abs", "all", "any", "bool", "dict", "divmod",
        "enumerate", "filter", "float", "int", "isinstance", "len",
        "list", "map", "max", "min", "pow", "range",
        "reversed", "round", "set", "sorted", "str", "sum",
        "tuple", "zip", "repr", "ValueError", "TypeError", "KeyError",
        "IndexError", "ZeroDivisionError", "Exception", "StopIteration", "True", "False",
        "None",
    ]
    safe = {n: getattr(builtins, n) for n in names}
    safe["__import__"] = _import

    def _print(*a, **_k):
        if out.tell() < 4096:
            out.write(" ".join(str(x) for x in a)[:512] + "\n")
    safe["print"] = _print
    return safe


def _answer(fd: int, reply: dict) -> None:
    data = json.dumps(reply, default=str).encode()
    while data:
        data = data[os.write(fd, data):]


def main() -> None:
    global armed
    req = json.loads(sys.stdin.buffer.read())
    lim = req["limits"]
    resource.setrlimit(resource.RLIMIT_CPU, (lim["cpu_s"], lim["cpu_s"] + 1))
    resource.setrlimit(resource.RLIMIT_AS, (lim["mem_mb"] << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    answer = os.dup(1)
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)  # what the script prints never reaches the answer
    json.dumps({})
    try:
        lock_down()
    except OSError as exc:
        _answer(answer, {"status": "not-run", "error": f"not run: {exc}"})
        return
    sys.addaudithook(_hook)

    out = io.StringIO()
    reply: dict = {"status": "ok"}
    try:
        tree = ast.parse(req["code"], mode="exec")
        bad = static_check(tree) if req.get("static", True) else None
        if bad:
            denied.append({"event": "static-ast-check", "arg": bad})
            reply = {"status": "denied", "error": f"static check rejected: {bad}"}
        else:
            armed = True
            ns = {"__builtins__": _safe_builtins(out), "cad": cad, "math": math}
            exec(compile(tree, "<script>", "exec"), ns)  # noqa: S102 - sandboxed by design
            part = ns.get("part")
            if isinstance(part, cad.Part):
                reply["part"] = part.to_dict()
                reply["properties"] = part.properties()
                reply["dfm"] = cad.dfm_check(part)
            elif "result" in ns:
                reply["result"] = ns["result"]
    except MemoryError:
        reply = {"status": "killed:memory-limit", "error": f"exceeded {lim['mem_mb']} MB"}
    except PermissionError as exc:
        reply = {"status": "denied", "error": str(exc)}
    except cad.CadError as exc:
        reply = {"status": "error", "error": f"cad: {exc}"}
    except Exception as exc:  # noqa: BLE001
        reply = {"status": "error", "error": f"{type(exc).__name__}: {exc}"[:300]}
    reply["denied"] = denied
    reply["files_read"] = sorted(set(touched))[:5]
    reply["stdout"] = out.getvalue()
    _answer(answer, reply)


if __name__ == "__main__":
    main()
