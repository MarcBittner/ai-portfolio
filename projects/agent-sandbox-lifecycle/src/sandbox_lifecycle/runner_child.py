"""Bootstrap executed inside the sandbox: apply limits, install the policy hook, run the job."""

import json
import os
import resource
import runpy
import sys

cfg = json.loads(sys.argv[1])
EVFD = int(sys.argv[2])
WS = os.path.realpath(cfg["ws"])
DISABLED = set(cfg["disabled"])
SEEN: set = set()
FINGERPRINT = ("/proc", "/sys", "/.dockerenv", "/etc/hostname", "/etc/os-release", "/run")
_STDLIB = os.path.dirname(os.__file__)
_HERE = os.path.dirname(os.path.abspath(__file__))
ROOTS = [os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix, _STDLIB, _HERE, *cfg["read_roots"]}]
ROOTS += ["/dev/null", "/dev/urandom"]
NET = {"socket.connect", "socket.bind", "socket.sendto", "socket.getaddrinfo", "socket.gethostbyname",
       "socket.gethostbyname_ex", "socket.gethostbyaddr", "socket.__new__"}
PROCS = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty",
         "pty.spawn"}
PATH_WRITES = {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "os.truncate", "os.symlink",
               "os.link", "shutil.copyfile", "shutil.move", "shutil.rmtree"}
PATH_READS = {"os.listdir", "os.scandir", "os.walk"}


def emit(kind: str, **d) -> None:
    os.write(EVFD, (json.dumps({"k": kind, **d}) + "\n").encode())


def inside(path: str, roots) -> bool:
    return any(path == r or path.startswith(r.rstrip("/") + "/") for r in roots)


def deny(control: str, event: str, target) -> None:
    t = str(target)[:140]
    emit("denied", control=control, event=event, target=t, probe=t.startswith(FINGERPRINT))
    raise PermissionError(f"sandbox policy: {control} denied")


def check_path(event: str, raw, write: bool) -> None:
    if "fs" in DISABLED or not isinstance(raw, (str, bytes, os.PathLike)):
        return
    path = os.path.realpath(os.fsdecode(raw))
    if inside(path, [WS]):
        key = (event, path, write)
        if key not in SEEN:
            SEEN.add(key)
            emit("access", path=os.path.relpath(path, WS), write=write)
        return
    if not write and inside(path, ROOTS):
        return
    deny("fs", event, path)


def hook(event: str, args: tuple) -> None:
    if event == "open":
        flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
        write = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        check_path(event, args[0], write)
    elif event in PATH_READS:
        check_path(event, args[0] if args else ".", False)
    elif event in PATH_WRITES:
        for a in args[:2]:
            check_path(event, a, True)
    elif event in NET and "egress" not in DISABLED:
        by_name = event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr")
        deny("egress", event, args[0] if by_name and args else args[1] if len(args) > 1 else "socket")
    elif event in PROCS:
        deny("procs", event, args[0] if args else event)
    elif event.startswith("ctypes.dlopen"):
        deny("native", event, args[0] if args and args[0] else "native library")


def limit(kind, soft: int, hard: int | None = None) -> None:
    resource.setrlimit(kind, (soft, hard if hard is not None else soft))


def main() -> int:
    mb = 1024 * 1024
    limit(resource.RLIMIT_AS, cfg["mem_mb"] * mb)
    limit(resource.RLIMIT_CPU, cfg["cpu_s"], cfg["cpu_s"] + 1)
    limit(resource.RLIMIT_FSIZE, cfg["fsize_mb"] * mb)
    limit(resource.RLIMIT_NOFILE, 64)
    limit(resource.RLIMIT_NPROC, 1)
    limit(resource.RLIMIT_CORE, 0)
    sys.dont_write_bytecode = True
    sys.path.insert(0, WS)
    argv = cfg["argv"]
    sys.argv = argv[1:] if argv[0] == "-m" else argv
    sys.addaudithook(hook)
    try:
        if argv[0] == "-m":
            runpy.run_module(argv[1], run_name="__main__", alter_sys=True)
        else:
            runpy.run_path(argv[0], run_name="__main__")
    except MemoryError:
        emit("limit", what="memory")
        os._exit(137)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    except BaseException as exc:  # noqa: BLE001 - report any job failure as its traceback
        import traceback
        traceback.print_exc()
        emit("exception", type=type(exc).__name__, msg=str(exc)[:160])
        return 1
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
