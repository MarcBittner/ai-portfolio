"""Grade one patch with one set of tests in a fresh interpreter."""
import ast
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

CHILD = str(Path(__file__).with_name("_child.py"))


def functions(source: str) -> dict[str, str]:
    return {n.name: ast.get_source_segment(source, n) for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}


def run(solution: str, tests: str, seed: int, timeout: float = 5) -> dict[str, dict]:
    names = list(functions(tests))
    job = json.dumps({"solution": solution, "tests": tests, "names": names})
    try:
        # The hash seed decides the order of a set, so a grader that depends on it is caught by changing the seed.
        done = subprocess.run([sys.executable, "-S", "-s", "-P", "-B", CHILD], input=job, capture_output=True, text=True,
                              timeout=timeout, check=False, env={"PYTHONHASHSEED": str(seed)})
        return json.loads(done.stdout)
    except subprocess.TimeoutExpired:
        message = f"stopped after {timeout:g} s"
    except ValueError:
        message = "the process ended without a verdict"
    return {n: {"ok": False, "message": message} for n in names}


@lru_cache(maxsize=4096)
def _cached(solution: str, tests: str, seed: int) -> str:
    return json.dumps(run(solution, tests, seed))


def grade(solution: str, tests: str, seed: int) -> dict[str, dict]:
    """Same patch, same tests, same seed: same verdict, so it is run once."""
    return json.loads(_cached(solution, tests, seed))
