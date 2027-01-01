"""The pool for measure/real_stack.py: each call takes 0.08 s, times the factor in the file CONTROL names."""

import os
import time


def app(environ, start_response):
    with open(os.environ["CONTROL"]) as f:
        time.sleep(0.08 * float(f.read() or 1))
    with open(os.environ["SERVED"], "a") as f:
        f.write(f"{time.time()}\n")
    start_response("200 OK", [("Content-Type", "text/plain"), ("Content-Length", "2")])
    return [b"ok"]
