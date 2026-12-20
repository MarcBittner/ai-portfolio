import builtins
import json
import resource
import sys
import time

ALLOWED = {"decimal", "collections", "itertools", "math", "typing", "dataclasses", "functools", "operator"}
SAFE = ["abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int", "isinstance", "len", "list", "map", "max", "min", "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip", "Exception", "ValueError", "KeyError", "TypeError", "print", "__build_class__"]


def guarded_import(name, *a, **k):
    if name.split(".")[0] not in ALLOWED:
        raise ImportError(f"import of {name} is not permitted")
    return builtins.__import__(name, *a, **k)


def main():
    resource.setrlimit(resource.RLIMIT_AS, (512 * 2**20, 512 * 2**20))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    job = json.load(sys.stdin)
    env = {"__builtins__": {**{n: getattr(builtins, n) for n in SAFE}, "__import__": guarded_import}, "__name__": "candidate"}
    out = {}
    try:
        exec(compile(job["code"], "candidate.py", "exec"), env)
        fn = env["build_pnl"]
    except BaseException as ex:
        print(json.dumps({"load_error": f"{type(ex).__name__}: {ex}"}))
        return
    for case in job["cases"]:
        t0 = time.perf_counter()
        try:
            res = fn(case["entries"], case["tenant"])
            out[case["name"]] = {"result": res, "secs": time.perf_counter() - t0}
        except BaseException as ex:
            out[case["name"]] = {"error": f"{type(ex).__name__}: {ex}", "secs": time.perf_counter() - t0}
    print(json.dumps({"cases": out}))


main()
