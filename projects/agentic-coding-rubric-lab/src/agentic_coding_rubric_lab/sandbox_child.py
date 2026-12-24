"""Runs submitted files inside a locked process: sandbox_child.py <workspace> tests | calls <function>.

The files and the standard modules they name are read first. Then the process gives up every system call but the
few that computing needs (seccomp allow-list, cannot be undone), and only then the first submitted line runs, from
memory. Where the lock cannot be set, nothing runs and the exit code is 125. In calls mode the answer goes to a copy of
stdout taken before the lock, and what submitted code prints goes nowhere."""
import sys

AT_START = set(sys.modules)

import ctypes  # noqa: E402
import json  # noqa: E402
import linecache  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import resource  # noqa: E402
import signal  # noqa: E402
import struct  # noqa: E402
import types  # noqa: E402
from importlib.machinery import BuiltinImporter, FrozenImporter, ModuleSpec, SourceFileLoader  # noqa: E402

NOT_RUN = 125
MEMORY = 150 * 1024 * 1024  # two at a time beside the web process have to fit MEM in oracle.conf
# Loaded before the lock when a submitted file mentions them; no other module can be imported afterwards.
MODULES = [
    "__future__", "abc", "array", "ast", "base64", "binascii", "bisect", "calendar", "cmath", "collections", "collections.abc", "colorsys",
    "contextlib", "copy", "csv", "dataclasses", "datetime", "decimal", "difflib", "doctest", "enum", "fractions", "functools",
    "graphlib", "hashlib", "heapq", "hmac", "html", "inspect", "io", "ipaddress", "itertools", "json", "keyword", "logging", "math",
    "numbers", "operator", "pprint", "queue", "random", "re", "reprlib", "secrets", "shlex", "stat", "statistics", "string", "struct",
    "textwrap", "time", "timeit", "token", "tokenize", "traceback", "types", "typing", "unicodedata", "unittest", "uuid", "warnings",
    "weakref", "zlib",
]
LAZY = {  # what these load on first use, which would be after the lock
    "strptime": ["_strptime"],
    "unittest": ["locale", "shutil"],
    "singledispatch": ["types", "typing", "weakref"],
    "singledispatchmethod": ["types", "typing", "weakref"],
    "most_common": ["heapq"],
    "timeit": ["traceback"],
    "uuid": ["hashlib", "random"],
    "N": ["unicodedata"],  # named characters in a string
    "encode": ["encodings.ascii", "encodings.latin_1", "encodings.cp1252", "encodings.utf_8_sig", "encodings.utf_16"],
}
LAZY["decode"] = LAZY["encode"]
# write, brk, mmap, munmap, mremap, madvise, exit_group, rt_sigreturn, clock_gettime, getrandom, setitimer
CALLS = {
    "x86_64": (0xC000003E, [1, 12, 9, 11, 25, 28, 231, 15, 228, 318, 38]),
    "aarch64": (0xC00000B7, [64, 214, 222, 215, 216, 233, 94, 139, 113, 278, 103]),
}


def limits() -> None:
    for what, most in (
        (resource.RLIMIT_CPU, 4), (resource.RLIMIT_AS, MEMORY), (resource.RLIMIT_FSIZE, 1_000_000), (resource.RLIMIT_NPROC, 64),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(what, (most, most))


class Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]


def _op(code: int, jt: int, jf: int, k: int) -> bytes:
    return struct.pack("HBBI", code, jt, jf, k)


def lock_down() -> None:
    if sys.platform != "linux" or os.uname().machine not in CALLS:
        raise OSError("the sandbox needs Linux on x86-64 or arm64")
    arch, allowed = CALLS[os.uname().machine]
    n = len(allowed)
    rules = [_op(0x20, 0, 0, 4), _op(0x15, 1, 0, arch), _op(0x06, 0, 0, 0x80000000), _op(0x20, 0, 0, 0)]
    rules += [_op(0x15, n - i, 0, nr) for i, nr in enumerate(allowed)]
    rules += [_op(0x06, 0, 0, 0x00050001), _op(0x06, 0, 0, 0x7FFF0000)]  # refused with EPERM; allowed
    libc = ctypes.CDLL(None, use_errno=True)
    prog = Prog(len(rules), b"".join(rules))
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(prog), 0, 0):
        raise OSError(ctypes.get_errno(), "the sandbox could not be locked")
    try:
        os.close(os.open("/", os.O_RDONLY))
    except PermissionError:
        return
    raise OSError("the sandbox is not locked")


class MemoryLoader(SourceFileLoader):
    def __init__(self, name: str, path: str, source: bytes):
        super().__init__(name, path)
        self.source = source

    def get_data(self, path: str) -> bytes:
        return self.source


class MemoryFinder:
    def __init__(self, ws: str, sources: dict[str, bytes]):
        self.ws, self.sources = ws, sources

    def find_spec(self, name, path=None, target=None):
        if name not in self.sources:
            return None
        file = os.path.join(self.ws, name + ".py")
        spec = ModuleSpec(name, MemoryLoader(name, file, self.sources[name]), origin=file)
        spec.has_location = True
        return spec


def read_workspace(ws: str) -> dict[str, bytes]:
    sources = {}
    for file in sorted(os.listdir(ws)):
        if file.endswith(".py"):
            path = os.path.join(ws, file)
            with open(path, "rb") as f:
                sources[file[:-3]] = f.read()
            lines = sources[file[:-3]].decode("utf-8", "replace").splitlines(keepends=True)
            linecache.cache[path] = (len(sources[file[:-3]]), None, lines, path)
    return sources


def preload(sources: dict[str, bytes]) -> None:
    words = set(re.findall(rb"\w+", b"\n".join(sources.values())))
    for name in MODULES:
        if all(part.encode() in words for part in name.split(".")):
            __import__(name)
    for word, names in LAZY.items():
        if word.encode() in words:
            for name in names:
                __import__(name)
    for name in sources:
        if name not in AT_START:
            sys.modules.pop(name, None)  # a submitted file wins over a standard module of the same name


def _show(kind, exc, tb) -> None:
    import traceback

    while tb and tb.tb_frame.f_code.co_filename == __file__:
        tb = tb.tb_next
    traceback.print_exception(kind, exc, tb)


def run_tests(ws: str, source: bytes) -> None:
    path = os.path.join(ws, "tests_visible.py")
    main = types.ModuleType("__main__")
    main.__file__ = path
    sys.modules["__main__"] = main
    sys.argv = ["tests_visible.py"]
    sys.excepthook = _show
    exec(compile(source, path, "exec"), main.__dict__)


def _alarm(*_):
    raise TimeoutError("call exceeded 1s")


def run_calls(name: str, cases: list, answer: int) -> None:
    out = []
    timeouts = 0
    try:
        import solution

        fn = getattr(solution, name)
    except BaseException:
        fn = None
    for args in cases:
        if fn is None:
            out.append(["err", "LoadError"])
            continue
        if timeouts >= 2:
            out.append(["err", "Timeout"])
            continue
        try:
            signal.setitimer(signal.ITIMER_REAL, 1.0)
            v = fn(*args)
            signal.setitimer(signal.ITIMER_REAL, 0)
            json.dumps(v)
            out.append(["ok", v])
        except BaseException as e:
            signal.setitimer(signal.ITIMER_REAL, 0)
            timeouts += isinstance(e, TimeoutError)
            out.append(["err", type(e).__name__])
    data = json.dumps(out).encode()
    while data:
        data = data[os.write(answer, data):]


def main() -> None:
    limits()
    ws, mode = sys.argv[1], sys.argv[2]
    sources = read_workspace(ws)
    preload(sources)
    if mode == "tests":
        import ast  # noqa: F401  (traceback uses it to point at the failing part of a line)
        import traceback  # noqa: F401
        import unicodedata  # noqa: F401  (the same, for a line with other than ASCII letters)
    else:
        name, cases = sys.argv[3], json.load(sys.stdin)
        signal.signal(signal.SIGALRM, _alarm)
        answer, null = os.dup(1), os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, 1)
        os.dup2(null, 2)
        os.close(null)
    sys.meta_path[:] = [BuiltinImporter, FrozenImporter, MemoryFinder(ws, sources)]
    try:
        lock_down()
    except OSError as e:
        print(f"not run: {e}", file=sys.stderr)
        sys.exit(NOT_RUN)
    if mode == "calls":
        run_calls(name, cases, answer)
    else:
        run_tests(ws, sources["tests_visible"])


if __name__ == "__main__":
    main()
