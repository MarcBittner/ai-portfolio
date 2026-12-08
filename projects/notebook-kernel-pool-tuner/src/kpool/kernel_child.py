"""A notebook kernel: one process per user that keeps state between cells. Limits are applied before any user code runs."""

import contextlib
import io
import json
import os
import resource
import sys
import traceback

MEM_MB = int(sys.argv[1])
TMP = os.path.realpath(sys.argv[2])
PROTO = os.fdopen(os.dup(1), "w", buffering=1)
resource.setrlimit(resource.RLIMIT_AS, (MEM_MB << 20, MEM_MB << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

DENY = {"socket.connect": "network", "socket.bind": "network", "socket.getaddrinfo": "network",
        "socket.sendto": "network", "subprocess.Popen": "process", "os.system": "process", "os.fork": "process",
        "os.exec": "process", "os.posix_spawn": "process", "os.spawn": "process", "os.forkpty": "process"}


def hook(event: str, args: tuple) -> None:
    if event in DENY:
        raise PermissionError(f"kernel policy: {DENY[event]} access is not allowed")
    writing = event == "open" and len(args) >= 3 and isinstance(args[0], (str, bytes)) and isinstance(args[2], int) \
        and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND)
    if writing and not os.path.realpath(os.fsdecode(args[0])).startswith(TMP):
        raise PermissionError("kernel policy: writes are only allowed in the kernel scratch directory")


sys.addaudithook(hook)
ns: dict = {"__name__": "__kernel__"}
for line in sys.stdin:
    code = json.loads(line)["code"]
    buf = io.StringIO()
    err = ""
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            try:
                val = eval(compile(code, "<cell>", "eval"), ns)
                if val is not None:
                    print(repr(val))
            except SyntaxError:
                exec(compile(code, "<cell>", "exec"), ns)
        except MemoryError:
            err = f"MemoryError: the kernel's {MEM_MB} MB memory limit was reached"
        except BaseException as e:
            err = "".join(traceback.format_exception_only(type(e), e)).strip()
    PROTO.write(json.dumps({"out": buf.getvalue()[:4000], "err": err}) + "\n")
