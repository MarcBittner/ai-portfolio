"""One process of the sample service. Every process runs the same application with all its routes;
which paths it gets is decided by the router alone."""

import asyncio
import json
import os
import socket
import threading
import time

import anyio.to_thread
import uvicorn


def _report(name: str, port: int, tick: list[float], limiter, pool) -> None:
    """Tell the lab how full the three limits are. From a thread, so it goes on while the event loop is blocked."""
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        gauge = {"name": name, "pid": os.getpid(), "loop_blocked": round(time.monotonic() - tick[0], 2),
                 "threads": int(limiter.borrowed_tokens), "threads_max": int(limiter.total_tokens),
                 "connections": pool.checkedout(), "connections_max": pool.size()}
        out.sendto(json.dumps(gauge).encode(), ("127.0.0.1", port))
        time.sleep(0.2)


async def _serve(sock: socket.socket, name: str, gauges: int, healthy: bool) -> None:
    from clinic.database import engine
    from clinic.main import app

    ready = False

    async def service(scope, receive, send):
        if scope["type"] == "http" and scope["path"] == "/_ready":
            await send({"type": "http.response.start", "status": 200 if ready and healthy else 409,
                        "headers": [(b"content-length", b"2")]})
            await send({"type": "http.response.body", "body": b"{}"})
            return
        await app(scope, receive, send)

    # A load balancer keeps connections open. If the service closed them first, a request could meet a closed one.
    server = uvicorn.Server(uvicorn.Config(service, lifespan="off", log_level="error", access_log=False,
                                           timeout_keep_alive=3600, timeout_graceful_shutdown=5, loop="asyncio",
                                           http="h11"))
    tick = [time.monotonic()]

    async def ticking():
        while True:
            tick[0] = time.monotonic()
            await asyncio.sleep(0.05)

    def warm():
        for connection in [engine.connect() for _ in range(engine.pool.size())]:
            connection.close()

    beat = asyncio.create_task(ticking())
    limiter = anyio.to_thread.current_default_thread_limiter()
    threading.Thread(target=_report, args=(name, gauges, tick, limiter, engine.pool), daemon=True).start()
    await asyncio.to_thread(warm)
    ready = True
    await server.serve(sockets=[sock])
    beat.cancel()


def run(sock: socket.socket, name: str, gauges: int, healthy: bool) -> None:
    os.environ["PGAPPNAME"] = f"clinic-{name}"
    asyncio.run(_serve(sock, name, gauges, healthy))
