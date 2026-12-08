"""Child process: runs one program against a list of cases and prints JSON. Stdlib only.

Input (stdin JSON): code, fn, cases [{args, expected?}], ref_code?, case_timeout.
A case without ``expected`` takes its expected value from ``ref_code`` (differential test).
"""

import builtins
import copy
import json
import resource
import signal
import sys
import time

BLOCKED = {"open", "exec", "eval", "compile", "input", "breakpoint", "help", "exit", "quit"}


class CaseTimeout(BaseException):
    pass


def _alarm(signum, frame):
    raise CaseTimeout()


def _namespace() -> dict:
    safe = {k: v for k, v in vars(builtins).items() if k not in BLOCKED}
    return {"__builtins__": safe, "__name__": "attempt"}


def _norm(value):
    return json.loads(json.dumps(value))


def _load(code: str, fn: str):
    ns = _namespace()
    exec(compile(code, "<attempt>", "exec"), ns)  # noqa: S102 - screened upstream, rlimited, no network
    return ns[fn]


def main() -> None:
    req = json.load(sys.stdin)
    resource.setrlimit(resource.RLIMIT_AS, (400 << 20, 400 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    signal.signal(signal.SIGALRM, _alarm)
    out: dict = {"load_error": None, "cases": []}
    try:
        func = _load(req["code"], req["fn"])
        ref = _load(req["ref_code"], req["fn"]) if req.get("ref_code") else None
    except BaseException as exc:  # noqa: BLE001
        out["load_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        print(json.dumps(out))
        return
    for case in req["cases"]:
        rec: dict = {"ok": False, "error": None, "got": None, "expected": None, "ms": 0}
        try:
            expected = case["expected"] if "expected" in case else _norm(ref(*copy.deepcopy(case["args"])))
            rec["expected"] = expected
            signal.setitimer(signal.ITIMER_REAL, req.get("case_timeout", 2.0))
            t0 = time.perf_counter()
            try:
                got = _norm(func(*copy.deepcopy(case["args"])))
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            rec["ms"] = round((time.perf_counter() - t0) * 1000, 1)
            rec["got"] = got
            rec["ok"] = got == expected
        except CaseTimeout:
            rec["error"] = "Timeout"
        except MemoryError:
            rec["error"] = "MemoryError"
        except Exception as exc:  # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        out["cases"].append(rec)
    print(json.dumps(out)[:2_000_000])


main()
