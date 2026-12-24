"""Loads the code once and forks every process of the lab from it, so that they share its memory.

It has no threads and no event loop, which is what makes forking safe. Orders come as lines of JSON on
stdin, events leave on stdout. When stdin closes, everything it started is stopped.
"""

import asyncio
import ctypes
import gc
import importlib
import json
import os
import resource
import select
import signal
import socket
import sys
import traceback

LIBC = ctypes.CDLL(None, use_errno=True)
PR_SET_PDEATHSIG = 1
OUTSIDE = {"insurer": "INSURER_URL", "bank": "BANK_URL", "writer": "WRITER_URL", "texts": "TEXT_SENDER_URL",
           "places": "PLACES_URL"}


def listen() -> socket.socket:
    # With the protocol named, because asyncio turns off Nagle's algorithm only on sockets that say TCP. Without
    # it every answer waits about 40 ms for an acknowledgement.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    return sock


def fork(name: str, body) -> int:
    pid = os.fork()
    if pid:
        return pid
    code = 1
    try:
        LIBC.prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
        with open("/proc/self/comm", "w") as comm:
            comm.write(f"lab-{name}"[:15])
        quiet = os.open(os.devnull, os.O_RDWR)
        os.dup2(quiet, 0)
        os.dup2(2, 1)
        body()
        code = 0
    except KeyboardInterrupt:
        code = 0
    except Exception:  # noqa: BLE001  (a child must never return into the loop of its parent)
        traceback.print_exc()
    finally:
        os._exit(code)


def say(**event) -> None:
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def main() -> None:
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    wanted = 16384 if hard == resource.RLIM_INFINITY else min(hard, 16384)
    resource.setrlimit(resource.RLIMIT_NOFILE, (max(soft, wanted), hard))
    gauges = int(sys.argv[1])
    outside = {name: listen() for name in OUTSIDE}
    router, load = listen(), listen()
    for name, variable in OUTSIDE.items():
        os.environ[variable] = f"http://127.0.0.1:{outside[name].getsockname()[1]}"

    # Loaded before the fork so that the workers share it, with what these libraries load at first use.
    for module in ("clinic.main", "psycopg", "sqlalchemy.dialects.postgresql.psycopg", "anyio._backends._asyncio",
                   "uvicorn.protocols.http.h11_impl", "uvicorn.protocols.websockets.auto", "uvicorn.loops.asyncio",
                   "uvicorn.lifespan.off", "httpcore._sync", "httpcore._async", "encodings.idna", "concurrent.futures.thread"):
        importlib.import_module(module)

    from . import load as load_module
    from . import outside as outside_module
    from . import router as router_module
    from . import seed, worker

    # The three helpers keep their address when they are started again, so nobody has to be told.
    helpers = {
        "outside": lambda: asyncio.run(outside_module.main(outside)),
        "router": lambda: asyncio.run(router_module.main(router)),
        "load": lambda: asyncio.run(load_module.main(load, router.getsockname()[1])),
    }
    gc.collect()
    gc.freeze()
    running: dict[int, str] = {}

    def start(name: str, body) -> int:
        pid = fork(name, body)
        running[pid] = name
        return pid

    helper_pids = {name: start(name, body) for name, body in helpers.items()}
    say(event="up", pids=helper_pids, router=router.getsockname()[1], load=load.getsockname()[1],
        outside={name: sock.getsockname()[1] for name, sock in outside.items()})

    waiting = b""
    while True:
        if select.select([0], [], [], 0.1)[0]:
            chunk = os.read(0, 65536)
            if not chunk:
                break
            waiting += chunk
        *lines, waiting = waiting.split(b"\n")
        for line in lines:
            order = json.loads(line)
            if order["op"] == "worker":
                sock = listen()
                name = order["name"]
                pid = start(name, lambda s=sock, n=name, h=order["healthy"]: worker.run(s, n, gauges, h))
                say(event="started", name=name, pid=pid, port=sock.getsockname()[1])
                sock.close()
            elif order["op"] == "seed":
                start("seed", seed.main)
            elif order["op"] == "stop" and order["pid"] in running:
                os.kill(order["pid"], signal.SIGKILL if order["now"] else signal.SIGTERM)
        while running:
            pid, status = os.waitpid(-1, os.WNOHANG)
            if not pid:
                break
            name = running.pop(pid, "?")
            say(event="exit", name=name, pid=pid, code=os.waitstatus_to_exitcode(status))
            if name in helpers:
                helper_pids[name] = start(name, helpers[name])
                say(event="helper", name=name, pid=helper_pids[name])
    for pid in running:
        os.kill(pid, signal.SIGKILL)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    main()
