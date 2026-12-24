"""Runs in its own process: load one patch, run each test function on it, print the verdicts as JSON."""
import io
import json
import sys
import traceback
import types


def failed_line(error: AssertionError, tests: str) -> str:
    """A bare assert has no message, so show the test line that failed."""
    lines = [f.lineno for f in traceback.extract_tb(error.__traceback__) if f.filename == "tests.py"]
    return f"AssertionError at: {tests.splitlines()[lines[-1] - 1].strip()}" if lines else "AssertionError"


def main() -> None:
    job = json.load(sys.stdin)
    out, sys.stdout = sys.stdout, io.StringIO()
    names, results = job["names"], {}
    module, tests = types.ModuleType("patch"), {}
    try:
        exec(compile(job["solution"], "patch.py", "exec"), module.__dict__)  # noqa: S102
        exec(compile(job["tests"], "tests.py", "exec"), tests)  # noqa: S102
    except Exception as error:  # noqa: BLE001
        results = {n: {"ok": False, "message": f"{type(error).__name__}: {error}"} for n in names}
    else:
        for name in names:
            try:
                tests[name](module)
                results[name] = {"ok": True, "message": ""}
            except AssertionError as error:
                message = f"AssertionError: {error}" if str(error) else failed_line(error, job["tests"])
                results[name] = {"ok": False, "message": message}
            except Exception as error:  # noqa: BLE001
                results[name] = {"ok": False, "message": f"{type(error).__name__}: {error}".rstrip(": ")}
    json.dump(results, out)


main()
