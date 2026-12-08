"""Child-side runtime: applies limits, installs the audit hook, runs the customer model.

Copied into a neutral directory per run and executed with ``python -I``. Standard
library only. Every message to the parent carries a per-run key so a model that
guesses a file descriptor cannot forge records.
"""
import builtins
import errno
import json
import os
import resource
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
    busy = [False]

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
        rp = os.path.realpath(os.fsdecode(p))
        if write:
            if not inside(rp, (work,)):
                deny("fs-write", "workdir-only writes", op=name, path=rp)
        elif inside(rp, (work,)):
            if sent[0] < 60:
                emit("access", detail={"op": name, "path": os.path.relpath(rp, work)})
        elif not inside(rp, read_ok):
            deny("fs-read", "filesystem allowlist", op=name, path=rp)

    def hook(name, a):
        if busy[0]:
            return
        busy[0] = True
        try:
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
        finally:
            busy[0] = False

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
