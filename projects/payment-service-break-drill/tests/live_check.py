"""Every drill against a running container: python3 tests/live_check.py http://127.0.0.1:8080"""

import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"

# kind, weakness, seconds, promise kept, failed step
DRILLS = [
    ("primary", "", 3, True, None),
    ("primary", "behind", 3, False, "How far behind is the replica?"),
    ("table", "", 3, True, None),
    ("table", "no_log", 8, False, "Replay the binary log"),
    ("table", "untested", 3, False, "Load the backup"),
    ("app", "", 3, True, None),
    ("cert", "", 3, True, None),
]


def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return reply.status, json.load(reply)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def drill(kind, weakness, when):
    end = time.time() + 60
    while True:
        status, data = call("/api/run", {"kind": kind, "weakness": weakness, "when": when})
        if status == 202:
            break
        assert status == 409 and time.time() < end, (status, data)
        time.sleep(1)
    while time.time() < end + 120:
        run = call("/api/state?run=" + data["run"])[1]["run"]
        if run["done"]:
            return run
        time.sleep(0.5)
    raise AssertionError("the drill did not finish")


def main():
    failures = 0
    for kind, weakness, when, kept, step in DRILLS:
        run = drill(kind, weakness, when)
        result = run["result"]
        good = bool(result) and (not run["error"] and result["verdict"]["kept"] is kept
                                 and result["verdict"].get("step") == step and result["doubled"] == 0
                                 and (result["lost"] == 0) is kept)
        failures += not good
        shown = result and {k: result[k] for k in ("down", "recovered", "accepted", "lost", "doubled", "resent")}
        print("ok  " if good else "FAIL", kind, weakness or "-", shown, flush=True)
        if not good:
            print(json.dumps(run, indent=1))
    assert call("/api/reset", {"run": ""})[0] == 200
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
