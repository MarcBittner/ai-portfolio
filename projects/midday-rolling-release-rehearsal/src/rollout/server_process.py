"""One made-up web server of the fleet. Standard library only, so that eight of them stay small.

It exits on SIGTERM without finishing what it is doing, so only draining protects a request.
"""

import json
import socket
import sys
import threading
import time
from pathlib import Path

LEAK_STEP = 8 * 1024
LEAK_SLOW_AFTER = 240 * LEAK_STEP
# Growth stops here so that eight leaking servers cannot fill the container.
LEAK_CEILING = 300 * LEAK_STEP

root, port, name = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
release = json.loads((root / "release.json").read_text())
config = dict(line.split("=", 1) for line in (root / "config.env").read_text().split())
fault = release["fault"]
held = []
orders = 0
lock = threading.Lock()


def order():
    global orders
    with lock:
        orders += 1
        count = orders
        if fault == "leak" and len(held) * LEAK_STEP < LEAK_CEILING:
            held.append(bytearray(LEAK_STEP))
    time.sleep(0.03 + (count % 7) * 0.005)
    if fault == "orders" and count % 4 == 0:
        return 500, "payment step failed: currency field missing"
    if fault == "config" and "PAYMENT_URL" not in config:
        return 500, "KeyError: 'PAYMENT_URL'"
    if len(held) * LEAK_STEP > LEAK_SLOW_AFTER:
        time.sleep(0.4)
    return 200, "ok"


def handle(conn):
    with conn:
        parts = conn.recv(1024).split()
        path = parts[1] if len(parts) > 1 else b""
        if path == b"/health":
            status, body = 200, "ok"
        elif path == b"/metrics":
            status = 200
            body = (
                "# TYPE app_held_bytes gauge\n"
                f'app_held_bytes{{server="{name}",version="{release["version"]}"}} {len(held) * LEAK_STEP}\n'
            )
        elif path == b"/report":
            time.sleep(2.5 + (time.monotonic_ns() % 1000) / 1000)
            status, body = 200, "report"
        else:
            status, body = order()
        data = body.encode()
        conn.sendall(
            f"HTTP/1.0 {status} X\r\nContent-Type: text/plain\r\nContent-Length: {len(data)}\r\n\r\n".encode() + data
        )


if fault == "crash":
    raise RuntimeError("cannot load the price table: its file format is newer than this release reads")

server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("127.0.0.1", port))
server.listen(128)
print(f"{name} serving release {release['version']}", flush=True)
while True:
    conn, _ = server.accept()
    threading.Thread(target=handle, args=(conn,), daemon=True).start()
