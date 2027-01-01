"""The child process that runs one build action.

It gives up every system call but the few that computing needs, before the first line of the action
runs. After that it has two pipes and nothing else, so a file, a folder listing, a module or a variable
can only arrive by asking the parent, and the parent writes down what was asked.
"""

import builtins
import ctypes
import importlib.abc
import importlib.util
import io
import json
import os
import platform
import resource
import stat
import struct
import sys
import time
from base64 import b64decode, b64encode

ROOT = "/workspace"
MODULES = [
    "argparse", "base64", "binascii", "bisect", "collections", "collections.abc", "configparser", "copy", "csv",
    "dataclasses", "decimal", "difflib", "enum", "fnmatch", "fractions", "functools", "glob", "hashlib", "heapq",
    "html", "io", "itertools", "json", "math", "operator", "os", "os.path", "pathlib", "posixpath", "random", "re",
    "shlex", "statistics", "string", "struct", "textwrap", "time", "tomllib", "traceback", "typing", "urllib.parse",
    "zlib",
]
HIDDEN = [
    "_strptime", "_pydecimal", "encodings.ascii", "encodings.latin_1", "encodings.utf_8_sig", "encodings.utf_16",
]

# read, write, brk, mmap, munmap, mremap, madvise, exit, exit_group, rt_sigreturn, clock_gettime, getrandom
CALLS = {
    "x86_64": (0xC000003E, [0, 1, 12, 9, 11, 25, 28, 60, 231, 15, 228, 318]),
    "aarch64": (0xC00000B7, [63, 64, 214, 222, 215, 216, 233, 93, 94, 139, 113, 278]),
}
REFUSE = 0x00050001  # the call fails with EPERM
ALLOW = 0x7FFF0000
KILL = 0x80000000


class Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]


def lock_down():
    if sys.platform != "linux" or platform.machine() not in CALLS:
        raise OSError("the sandbox needs Linux on x86-64 or arm64")
    arch, allowed = CALLS[platform.machine()]

    def op(code, jt, jf, k):
        return struct.pack("HBBI", code, jt, jf, k)

    rules = [op(0x20, 0, 0, 4), op(0x15, 1, 0, arch), op(0x06, 0, 0, KILL), op(0x20, 0, 0, 0)]
    rules += [op(0x15, len(allowed) - i, 0, nr) for i, nr in enumerate(allowed)]
    rules += [op(0x06, 0, 0, REFUSE), op(0x06, 0, 0, ALLOW)]
    libc = ctypes.CDLL(None, use_errno=True)
    prog = Prog(len(rules), b"".join(rules))
    # PR_SET_DUMPABLE off, PR_SET_NO_NEW_PRIVS on, PR_SET_SECCOMP with a filter
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, ctypes.byref(prog), 0, 0):
        raise OSError(ctypes.get_errno(), "the sandbox could not be locked")
    try:
        os.close(os.open("/", os.O_RDONLY))
    except PermissionError:
        return
    raise OSError("the sandbox is not locked")


def send(message):
    data = json.dumps(message).encode()
    data = struct.pack(">I", len(data)) + data
    while data:
        data = data[os.write(1, data) :]


def receive():
    def exactly(n):
        got = b""
        while len(got) < n:
            part = os.read(0, n - len(got))
            if not part:
                raise EOFError
            got += part
        return got

    return json.loads(exactly(struct.unpack(">I", exactly(4))[0]))


def ask(op, **args):
    send({"op": op, **args})
    return receive()


def raise_for(answer, path):
    if "error" in answer:
        kind = {"missing": FileNotFoundError, "folder": IsADirectoryError, "file": NotADirectoryError}
        raise kind.get(answer["error"], PermissionError)(answer.get("errno", 1), answer["why"], str(path))
    return answer


class Output(io.BytesIO):
    """An output is handed to the parent when it is closed."""

    def __init__(self, path):
        super().__init__()
        self.path = path

    def close(self):
        if not self.closed:
            path, self.path = self.path, None
            if path is not None:
                raise_for(ask("write", path=path, data=b64encode(self.getvalue()).decode()), path)
        super().close()


pending = []


def workspace_open(path, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):
    path = os.fspath(path)
    if not isinstance(path, str):
        raise TypeError("the sandbox opens files by text path only")
    kind = mode.replace("b", "").replace("t", "")
    if kind == "r":
        raw = io.BytesIO(b64decode(raise_for(ask("read", path=path), path)["data"]))
    elif kind in ("w", "x"):
        raise_for(ask("claim", path=path), path)
        raw = Output(path)
    else:
        raise ValueError(f"mode {mode!r} is not available here: an action reads inputs and writes whole outputs")
    raw.name = path
    handle = raw if "b" in mode else io.TextIOWrapper(raw, encoding=encoding or "utf-8", errors=errors, newline=newline)
    if kind != "r":
        pending.append(handle)
    return handle


def workspace_stat(path, *, dir_fd=None, follow_symlinks=True):
    got = raise_for(ask("stat", path=os.fspath(path)), path)
    mode = stat.S_IFDIR | 0o755 if got["folder"] else stat.S_IFREG | 0o644
    return os.stat_result((mode, 0, 0, 1, 0, 0, got["size"], 0, 0, 0))


class Entry:
    def __init__(self, folder, name, is_folder):
        self.name, self.path, self._folder = name, os.path.join(folder, name), is_folder

    def is_dir(self, *, follow_symlinks=True):
        return self._folder

    def is_file(self, *, follow_symlinks=True):
        return not self._folder

    def is_symlink(self):
        return False

    def stat(self, *, follow_symlinks=True):
        return workspace_stat(self.path)

    def __fspath__(self):
        return self.path


class Scan:
    def __init__(self, entries):
        self._left = iter(entries)

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._left)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def close(self):
        pass


def workspace_scandir(path="."):
    path = os.fspath(path)
    return Scan(Entry(path, n, f) for n, f in raise_for(ask("list", path=path), path)["entries"])


class Environ(dict):
    """Each look at a variable is reported, also when it is not set."""

    def __getitem__(self, name):
        value = ask("env", name=str(name))["value"]
        if value is None:
            raise KeyError(name)
        return value

    def get(self, name, default=None):
        try:
            return self[name]
        except KeyError:
            return default

    def __contains__(self, name):
        return ask("env", name=str(name))["value"] is not None

    def keys(self):
        return ask("environ")["names"]

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())

    def items(self):
        return [(k, self[k]) for k in self.keys()]

    def values(self):
        return [v for _, v in self.items()]

    def copy(self):
        return dict(self.items())


class WorkspaceImports(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        got = ask("module", name=name)
        if "path" not in got:
            return None
        spec = importlib.util.spec_from_loader(name, self, origin=got["path"], is_package=got["package"])
        spec.loader_state = got
        return spec

    def exec_module(self, module):
        got = module.__spec__.loader_state
        module.__file__ = f"{ROOT}/{got['path']}"
        exec(compile(b64decode(got["data"]), got["path"], "exec"), module.__dict__)


class Log(io.TextIOBase):
    def writable(self):
        return True

    def write(self, text):
        if text:
            send({"op": "log", "text": str(text)[:4000]})
        return len(text)


def set_clock(now):
    """The action sees the time the parent chose, so a second run can be given another day."""
    state = [float(now)]
    real = {n: getattr(time, n) for n in ("localtime", "gmtime", "ctime", "asctime", "strftime")}

    def sleep(seconds):
        state[0] += max(0.0, seconds)

    time.time = lambda: state[0]
    time.time_ns = lambda: int(state[0] * 10**9)
    time.sleep = sleep
    time.localtime = lambda s=None: real["gmtime"](state[0] if s is None else s)
    time.gmtime = lambda s=None: real["gmtime"](state[0] if s is None else s)
    time.asctime = lambda t=None: real["asctime"](t or time.gmtime())
    time.ctime = lambda s=None: real["asctime"](time.gmtime(s))
    time.strftime = lambda form, t=None: real["strftime"](form, t or time.gmtime())


def take_over_the_folders():
    """Before pathlib and glob are loaded: newer versions of them keep their own reference to these."""
    os.stat = os.lstat = workspace_stat
    os.scandir = workspace_scandir
    os.listdir = lambda path=".": [e.name for e in workspace_scandir(path)]


def take_over_the_workspace():
    builtins.open = io.open = workspace_open
    os.getcwd = lambda: ROOT
    os.mkdir = os.makedirs = lambda *a, **k: None  # folders exist only as part of an output's path
    os.environ = Environ()  # noqa: B003
    sys.path[:] = []
    sys.meta_path[:] = [WorkspaceImports()]
    sys.stdout = sys.stderr = Log()


def where(error, script):
    line, tb = "", error.__traceback__
    while tb:
        name = tb.tb_frame.f_code.co_filename
        if not name.startswith(("/", "<")):
            line = f"{name} line {tb.tb_lineno}: "
        tb = tb.tb_next
    if isinstance(error, SyntaxError) and error.filename and not error.filename.startswith("/"):
        line = f"{error.filename} line {error.lineno}: "
    hint = " (not in the workspace, and not in this sandbox's Python)" if isinstance(error, ModuleNotFoundError) else ""
    return f"{line}{type(error).__name__}{': ' if str(error) else ''}{error}{hint}"[:1500]


def main():
    if sys.version_info[:2] != (3, 11):
        send({"op": "unlocked", "why": "the sandbox replaces file functions of Python 3.11 and needs that version"})
        return
    memory = 80 * 2**20
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    sys.modules["_datetime"] = None  # the C version reads the real clock and cannot be given another day
    take_over_the_folders()
    import datetime  # noqa: F401

    for name in [*MODULES, *HIDDEN]:
        __import__(name)
    job = receive()
    try:
        lock_down()
    except OSError as error:
        send({"op": "unlocked", "why": str(error)})
        return
    set_clock(job["clock"])
    take_over_the_workspace()
    sys.argv = [job["run"], *job["args"]]
    scope = {"__name__": "__main__", "__file__": f"{ROOT}/{job['run']}", "__builtins__": builtins}
    failure = None
    try:
        exec(compile(b64decode(job["source"]), job["run"], "exec"), scope)
    except SystemExit as error:
        if error.code not in (None, 0):
            failure = f"exit {error.code}"
    except BaseException as error:
        failure = where(error, job["run"])
    if failure is None:
        try:
            for handle in pending:
                handle.close()
        except BaseException as error:
            failure = where(error, job["run"])
    send({"op": "done", "failure": failure})


if __name__ == "__main__":
    main()
    os._exit(0)
