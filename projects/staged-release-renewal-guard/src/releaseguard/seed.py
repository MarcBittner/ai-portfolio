"""Runs the pipeline once: made-up events go over HTTP into the intake, SQL turns them into daily totals."""

import http.client
import json
import os
import socket
import sqlite3
import sys
import threading
import time
from itertools import islice

import uvicorn

from . import figures, intake, world

SHARES = (1, 5, 10, 50)
BATCH = 5000


def build(path, scale: float = 1.0, shares=SHARES) -> None:
    path = str(path)
    work = path + ".building"
    if os.path.exists(work):
        os.remove(work)
    app = intake.create_app(work)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False,
                                           timeout_keep_alive=3600))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("the intake did not start")
        time.sleep(0.02)
    conn = sqlite3.connect(work)
    try:
        client = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        for release in world.RELEASES:
            for share in shares:
                stream = world.events(release, share, scale)
                while chunk := list(islice(stream, BATCH)):
                    body = json.dumps({"release": release, "share": share, "events": chunk})
                    client.request("POST", "/events", body, {"content-type": "application/json"})
                    reply = client.getresponse()
                    text = reply.read()
                    if reply.status != 200:
                        raise RuntimeError(f"intake answered {reply.status}: {text[:200]!r}")
                series = figures.totals(conn, release, share, world.HORIZON)
                figures.store(conn, f"{release}:{share}", series)
                conn.execute("DELETE FROM events WHERE world = ?", (f"{release}:{share}",))
                conn.commit()
        conn.execute("VACUUM")
    finally:
        conn.close()
        server.should_exit = True
        thread.join(10)
    os.replace(work, path)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("FIGURES_DB", "figures.db"))
