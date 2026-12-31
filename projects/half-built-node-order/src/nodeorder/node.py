"""A stand-in node: a small process that falls behind its chain, catches up, and says how far it is.

Started with `python -I -S node.py TIP SECONDS LIFETIME`; prints its port. No real chain is contacted.
"""

import os
import socket
import sys
import time


def main() -> None:
    tip, seconds, lifetime = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    server.settimeout(0.5)
    print(server.getsockname()[1], flush=True)
    started, parent = time.monotonic(), os.getppid()
    while time.monotonic() - started < lifetime and os.getppid() == parent:
        try:
            conn, _ = server.accept()
        except TimeoutError:
            continue
        done = min(1.0, (time.monotonic() - started) / max(seconds, 0.001))
        with conn:
            conn.sendall(f"{int(tip * done)}\n".encode())


if __name__ == "__main__":
    main()
