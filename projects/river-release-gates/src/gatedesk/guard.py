"""Runs the sandbox tests with every outbound connection refused, and records who asked for one."""
import json
import os
import socket
import sys
import traceback
import unittest

ROOT = os.getcwd()
calls = []


def refuse(target):
    frames = [f for f in traceback.extract_stack() if f.filename.startswith(ROOT + os.sep)]
    where = frames[-1] if frames else None
    calls.append({
        "file": os.path.relpath(where.filename, ROOT) if where else "?",
        "line": where.lineno if where else 0,
        "host": str(target),
    })
    raise OSError(f"sandbox refused a connection to {target}")


def main():
    socket.create_connection = lambda address, *a, **k: refuse(address[0])
    socket.getaddrinfo = lambda host, *a, **k: refuse(host)
    socket.socket.connect = lambda self, address: refuse(address[0])
    socket.socket.connect_ex = lambda self, address: refuse(address[0])
    sys.path.insert(0, ROOT)
    suite = unittest.defaultTestLoader.discover("tests", top_level_dir=ROOT)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    with open(os.environ["GUARD_REPORT"], "w") as handle:
        json.dump({"calls": calls, "ran": result.testsRun, "failed": len(result.failures) + len(result.errors)}, handle)


if __name__ == "__main__":
    main()
