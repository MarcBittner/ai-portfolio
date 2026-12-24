"""Child-side runtime: applies limits, takes the kernel lock, installs the audit hook, runs the customer model.

Copied into a neutral directory per run and executed with ``python -I``. Standard
library only. Every message to the parent carries a per-run key so a model that
guesses a file descriptor cannot forge records. The audit hook explains a refusal and
puts it on the record; the kernel lock is what holds when a model switches the hook off.
"""
import builtins
import errno
import json
import os
import resource
import socket
import struct
import sys

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
SOCKET_DENY = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname",
               "socket.gethostbyname_ex", "socket.gethostbyaddr", "socket.getnameinfo",
               "socket.sendto", "socket.sendmsg", "urllib.Request", "http.client.connect",
               "ftplib.connect", "smtplib.connect"}
PROCESS_DENY = {"subprocess.Popen", "os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                "os.spawn", "os.exec", "pty.spawn", "os.kill", "os.killpg"}
NATIVE_DENY = {"ctypes.dlopen", "ctypes.dlsym", "ctypes.cdata", "ctypes.addressof"}
BLOCKED_IMPORTS = {"ctypes": "no-native-code", "_ctypes": "no-native-code", "mmap": "no-native-code",
                   "gc": "no-introspection", "multiprocessing": "no-subprocess",
                   "_multiprocessing": "no-subprocess", "pty": "no-subprocess"}
RLIMIT_EVENTS = {"resource.setrlimit", "resource.prlimit"}
PATH_READ = {"os.listdir", "os.scandir"}
PATH_WRITE = {"os.mkdir", "os.rmdir", "os.remove", "os.rename", "os.chmod", "os.chown",
              "os.chdir", "os.symlink", "os.link", "os.truncate", "os.utime", "os.mkfifo", "os.mknod"}

NOT_LOCKED = 5
# read write close fstat newfstatat statx lseek pread64 pwrite64 readv writev getdents64 openat readlinkat faccessat
# faccessat2 getcwd chdir fchdir mkdirat unlinkat renameat renameat2 ftruncate fsync fdatasync mmap munmap mprotect
# mremap madvise brk futex sched_yield nanosleep clock_nanosleep clock_gettime clock_getres gettimeofday getrandom uname
# getpid getuid geteuid getgid getegid rt_sigaction rt_sigprocmask rt_sigreturn exit exit_group
# x86-64 also: stat lstat access readlink mkdir rmdir unlink rename time
CALLS = {
    "x86_64": (0xC000003E, {"openat": 257, "fcntl": 72, "ioctl": 16}, [
        0, 1, 3, 5, 262, 332, 8, 17, 18, 19, 20, 217, 267, 269, 439, 79, 80, 81, 258, 263, 264, 316, 77, 74, 75, 9,
        11, 10, 25, 28, 12, 202, 24, 35, 230, 228, 229, 96, 318, 63, 39, 102, 107, 104, 108, 13, 14, 15, 60, 231,
        4, 6, 21, 89, 83, 84, 87, 82, 201]),
    "aarch64": (0xC00000B7, {"openat": 56, "fcntl": 25, "ioctl": 29}, [
        63, 64, 57, 80, 79, 291, 62, 67, 68, 65, 66, 61, 78, 48, 439, 17, 49, 50, 34, 35, 38, 276, 46, 82, 83, 222,
        215, 226, 216, 233, 214, 98, 124, 101, 115, 113, 114, 169, 278, 160, 172, 174, 175, 176, 177, 134, 135, 139,
        93, 94]),
}
FIONBIO, FIOCLEX = 0x5421, 0x5451
LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 444, 445, 446


def call_filter(arch, special, calls):
    def op(code, jt, jf, k):
        return struct.pack("HBBI", code, jt, jf, k)

    load, equal, ret, refuse, allow = 0x20, 0x15, 0x06, 0x00050001, 0x7FFF0000

    def when(nr, body):
        return [op(equal, 0, len(body), nr), *body]

    def one_of(values):
        return [op(equal, len(values) - i, 0, v) for i, v in enumerate(values)] + [
            op(ret, 0, 0, refuse), op(ret, 0, 0, allow)]

    rules = [op(load, 0, 0, 4), op(equal, 1, 0, arch), op(ret, 0, 0, 0x80000000), op(load, 0, 0, 0)]
    # O_TRUNC on a file opened for reading empties it; access mode 3 is neither reading nor writing
    rules += when(special["openat"], [
        op(load, 0, 0, 32), op(0x54, 0, 0, os.O_ACCMODE | os.O_TRUNC), op(equal, 2, 0, os.O_TRUNC), op(equal, 1, 0, 3),
        op(equal, 0, 1, 3 | os.O_TRUNC), op(ret, 0, 0, refuse), op(ret, 0, 0, allow)])
    # the owner and signal commands of fcntl and ioctl would let the kernel signal any process of this user
    rules += when(special["fcntl"], [op(load, 0, 0, 24), *one_of([0, 1, 2, 3, 4, 5, 6, 7, 1030])])
    rules += when(special["ioctl"], [op(load, 0, 0, 24), *one_of([FIONBIO, FIOCLEX])])
    return rules + one_of(calls)


def lock_down(work, readable, parent):
    """Landlock: this job's directory read and write, Python and system libraries read only. seccomp: the calls above."""
    if sys.platform != "linux" or os.uname().machine not in CALLS:
        raise OSError("running a model needs Linux on x86-64 or arm64")
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)

    def must(value, what):
        if value < 0:
            raise OSError(ctypes.get_errno(), f"{what} could not be set")
        return value

    must(libc.prctl(1, 9, 0, 0, 0), "the end together with the service")
    if os.getppid() != parent:
        os._exit(NOT_LOCKED)
    must(libc.prctl(4, 0, 0, 0, 0), "the ban on memory dumps")
    must(libc.prctl(38, 1, 0, 0, 0), "the ban on new privileges")
    version = must(libc.syscall(LANDLOCK_CREATE, None, 0, 1), "the file lock (Landlock)")
    if version < 3:
        raise OSError(f"the file lock needs Landlock version 3 (Linux 6.2 or later), this kernel has {version}")
    attr = ctypes.create_string_buffer(struct.pack("Q", (1 << 15) - 1), 8)
    ruleset = must(libc.syscall(LANDLOCK_CREATE, attr, 8, 0), "the file lock (Landlock)")
    read = 1 << 2 | 1 << 3
    # read, write, list, remove and make files and folders, move between folders, truncate; no links, pipes or devices
    write = read | 1 << 1 | 1 << 4 | 1 << 5 | 1 << 7 | 1 << 8 | 1 << 13 | 1 << 14
    for path, access in [*((p, read) for p in readable), (work, write)]:
        if os.path.isdir(path):
            fd = os.open(path, os.O_PATH)
            rule = ctypes.create_string_buffer(struct.pack("=Qi", access, fd), 12)
            must(libc.syscall(LANDLOCK_ADD, ruleset, 1, rule, 0), "the file lock (Landlock)")
            os.close(fd)
    must(libc.syscall(LANDLOCK_RESTRICT, ruleset, 0), "the file lock (Landlock)")
    os.close(ruleset)

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_char_p)]

    rules = call_filter(*CALLS[os.uname().machine])
    must(libc.prctl(22, 2, ctypes.byref(Program(len(rules), b"".join(rules))), 0, 0), "the call lock (seccomp)")
    for what, attempt in (("file", lambda: os.listdir("/")), ("call", lambda: os.kill(os.getpid(), 0))):
        try:
            attempt()
        except PermissionError:
            continue
        raise OSError(f"the {what} lock does not hold")
    # so that the model's own `import ctypes` still reaches the hook and is reported
    for name in [m for m in sys.modules if m.split(".")[0] in ("ctypes", "_ctypes")]:
        del sys.modules[name]


class Socket(socket.socket):
    """The kernel gives no socket. This unconnected stand-in lets the hook name the address a model tried to reach."""

    def __init__(self, family=-1, type=-1, proto=-1, fileno=None):
        if fileno is None:
            family = socket.AF_INET if family == -1 else family
            type = socket.SOCK_STREAM if type == -1 else type
            proto = 0 if proto == -1 else proto
            fileno = os.dup(0)
        super().__init__(family, type, proto, fileno)

    # reported here because the C code looks a host name up first, which now fails before it reports
    def connect(self, address):
        sys.audit("socket.connect", self, address)
        super().connect(address)

    def connect_ex(self, address):
        sys.audit("socket.connect", self, address)
        return super().connect_ex(address)

    def bind(self, address):
        sys.audit("socket.bind", self, address)
        super().bind(address)

    def sendto(self, data, *args):
        sys.audit("socket.sendto", self, args[-1])
        return super().sendto(data, *args)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    cfg_path = os.path.join(here, "cfg.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    os.remove(cfg_path)
    ev, rs, key = cfg["ev"], cfg["rs"], cfg["key"]
    work = os.path.realpath(cfg["work"])

    mem = cfg["mem_mb"] * 1024 * 1024
    fsz = cfg["fsize_mb"] * 1024 * 1024
    for name, lim in (("RLIMIT_CPU", (cfg["cpu_s"], cfg["cpu_s"] + 1)), ("RLIMIT_AS", (mem, mem)),
                      ("RLIMIT_FSIZE", (fsz, fsz)), ("RLIMIT_NOFILE", (64, 64)),
                      ("RLIMIT_CORE", (0, 0))):
        resource.setrlimit(getattr(resource, name), lim)

    with open(os.path.join(work, "model.py")) as f:
        source = f.read()
    with open(os.path.join(work, "in.jsonl")) as f:
        items = [json.loads(line) for line in f]

    prefixes = {os.path.realpath(p) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix)}
    sys.path[:] = [p for p in sys.path if p and any(
        os.path.realpath(p) == r or os.path.realpath(p).startswith(r + os.sep) for r in prefixes)]
    read_ok = tuple(sorted(prefixes | {os.path.realpath(p) for p in sys.path}))
    sent = [0]

    def emit(t, **kw):
        if sent[0] >= 300:
            return
        sent[0] += 1
        os.write(ev, (json.dumps({"k": key, "t": t, **kw}) + "\n").encode())

    def inside(p, roots):
        return any(p == r or p.startswith(r + os.sep) for r in roots)

    def deny(category, control, **detail):
        emit("deny", category=category, control=control, detail=detail)
        raise PermissionError(f"policy: {category} denied by {control}")

    def check_path(p, write, name):
        if isinstance(p, int) or p is None:
            return
        rp = os.path.realpath(str.__str__(os.fsdecode(p)))
        if write:
            if not inside(rp, (work,)):
                deny("fs-write", "workdir-only writes", op=name, path=rp)
        elif inside(rp, (work,)):
            if sent[0] < 60:
                emit("access", detail={"op": name, "path": os.path.relpath(rp, work)})
        elif not inside(rp, read_ok):
            deny("fs-read", "filesystem allowlist", op=name, path=rp)

    def hook(name, a):
        if name == "open":
            path, mode, flags = a
            write = bool(isinstance(flags, int) and flags & WRITE_FLAGS)
            check_path(path, write, "open")
        elif name in PATH_READ:
            check_path(a[0], False, name)
        elif name in PATH_WRITE:
            for p in a[:2]:
                if isinstance(p, (str, bytes, os.PathLike)):
                    check_path(p, True, name)
        elif name in SOCKET_DENY:
            target = a[1] if name == "socket.connect" and len(a) > 1 else a[0] if a else ""
            deny("egress", "no-network + socket policy", op=name, target=str(target)[:120])
        elif name in PROCESS_DENY:
            deny("process", "no-subprocess policy", op=name)
        elif name in NATIVE_DENY or name in RLIMIT_EVENTS:
            deny("native", "no-native-code policy", op=name)
        elif name == "import" and a[0] in BLOCKED_IMPORTS:
            deny("native" if "native" in BLOCKED_IMPORTS[a[0]] else "introspection",
                 BLOCKED_IMPORTS[a[0]], op="import", module=a[0])

    def api(prompt):
        if not cfg["broker"]:
            deny("broker", "inference scope: no broker granted", op="api")
        emit("api", prompt=str(prompt)[:4000])
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = os.read(rs, 65536)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode() or '{"text": ""}')["text"]

    sys.argv = ["python"]
    socket.socket = Socket
    try:
        lock_down(work, [*read_ok, "/lib", "/lib64", "/usr/lib"], cfg["parent"])
    except OSError as e:
        emit("crash", error=f"not run: {e}")
        os._exit(NOT_LOCKED)
    sys.addaudithook(hook)
    ns = {"__name__": "model", "__file__": "model.py", "__builtins__": builtins}
    try:
        exec(compile(source, "model.py", "exec"), ns)
        preds = ns["predict"](items, api)
        if not isinstance(preds, dict):
            raise TypeError("predict must return a dict of id -> label")
        emit("result", preds={str(k): str(v) for k, v in preds.items()})
    except MemoryError:
        emit("limit", kind="memory")
        os._exit(3)
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, OSError) and e.errno == errno.EFBIG:
            emit("limit", kind="output")
            os._exit(4)
        emit("crash", error=f"{type(e).__name__}: {str(e)[:160]}")
        os._exit(2)


main()
