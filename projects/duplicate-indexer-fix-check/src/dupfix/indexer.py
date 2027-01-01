"""A tiny stand-in for one program on a server: it holds memory, stores blocks and answers on a port.

It is started with `python -I -S`, so it uses the standard library only and stays small.
"""

import binascii
import collections
import json
import os
import select
import signal
import socket
import sys
import time

WINDOW = 1.2  # seconds: a request older than this no longer counts as "an app is asking"
ABANDONED_AFTER = 30  # seconds without a sign of life from the owner of the set


def record(network, block):
    digest = binascii.crc32(f"{network}:{block}".encode())
    return json.dumps({"block": block, "network": network, "hash": f"{digest:08x}", "made_up_body": "0" * 400})


def store_blocks(data, network, first, head):
    os.makedirs(data, exist_ok=True)
    path = os.path.join(data, "blocks.jsonl")
    if os.path.exists(path):
        return
    with open(path + ".part", "w") as out:
        out.writelines(record(network, block) + "\n" for block in range(first, head + 1))
    os.replace(path + ".part", path)
    with open(os.path.join(data, "network"), "w") as out:
        out.write(network)


def serve(args):
    held = b"\x01" * (int(float(args["hold-mb"]) * 1024 * 1024))
    if args.get("data"):
        store_blocks(args["data"], args["network"], int(args["start-block"]), int(args["head"]))
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(16)
    info = {key: args.get(key) for key in ("project", "service", "network", "data")}
    info.update(pid=os.getpid(), port=listener.getsockname()[1])
    run_file = args["run-file"]
    with open(run_file + ".part", "w") as out:
        json.dump(info, out)
    os.replace(run_file + ".part", run_file)
    asked = collections.deque()
    total = 0

    def stop(*_):
        try:
            os.unlink(run_file)
        except FileNotFoundError:
            pass
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    while True:
        readable, _, _ = select.select([listener], [], [], 0.5)
        now = time.monotonic()
        while asked and now - asked[0] > WINDOW:
            asked.popleft()
        if not os.path.exists(run_file) or abandoned(args.get("beat")):
            sys.exit(0)
        if not readable:
            continue
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(1)
            try:
                words = connection.recv(100).split()
                if words[:1] == [b"block"]:
                    asked.append(now)
                    total += 1
                    reply = record(args["network"], int(words[1]))
                else:
                    reply = json.dumps({"network": args["network"], "asked_lately": len(asked), "asked": total,
                                        "held_bytes": len(held)})
                connection.sendall(reply.encode())
            except (OSError, ValueError, IndexError):
                pass


def abandoned(beat):
    if not beat:
        return False
    try:
        return time.time() - os.path.getmtime(beat) > ABANDONED_AFTER
    except FileNotFoundError:
        return True


if __name__ == "__main__":
    serve({sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1, 2)})
