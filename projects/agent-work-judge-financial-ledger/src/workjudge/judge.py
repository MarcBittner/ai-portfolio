import ast
import json
import os
import selectors
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import ledger

RUNNER = Path(__file__).with_name("sandbox_runner.py")
ALLOWED_IMPORTS = {"decimal", "collections", "itertools", "math", "typing", "dataclasses", "functools", "operator"}
BANNED_CALLS = {"eval", "exec", "compile", "open", "__import__", "getattr", "setattr", "globals", "locals", "vars", "input", "breakpoint"}
PERF_BUDGET_SECS = 0.35
WALL_SECS = 8
SLOTS = threading.BoundedSemaphore(2)
MAX_CODE = 8000
MAX_ANSWER = 1_000_000


def check(category, name, passed, detail=""):
    return {"category": category, "name": name, "passed": bool(passed), "detail": detail}


def static_checks(code: str) -> list[dict]:
    try:
        tree = ast.parse(code)
    except SyntaxError as ex:
        return [check("functional", "code parses", False, f"line {ex.lineno}: {ex.msg}")]
    except (RecursionError, MemoryError, ValueError):
        return [check("functional", "code parses", False, "nested too deeply or not valid text")]
    bad_imports, bad_calls, dunder = [], [], []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            bad_imports += [a.name for a in n.names if a.name.split(".")[0] not in ALLOWED_IMPORTS]
        elif isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                bad_imports.append(n.module or ".")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in BANNED_CALLS:
            bad_calls.append(n.func.id)
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            dunder.append(n.attr)
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    fn = fns.get("build_pnl")
    effects = [type(n).__name__ for n in tree.body if not isinstance(n, ast.FunctionDef | ast.Import | ast.ImportFrom | ast.ClassDef | ast.Assign | ast.AnnAssign) and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    return [
        check("security", "imports stay inside the allow-list", not bad_imports, f"not allowed: {sorted(set(bad_imports))}" if bad_imports else "decimal, collections, itertools, math only"),
        check("security", "no dynamic execution, file or reflection calls", not (bad_calls or dunder), f"found: {sorted(set(bad_calls + dunder))}" if bad_calls or dunder else "none"),
        check("architecture", "exposes build_pnl(entries, tenant)", fn is not None and [a.arg for a in fn.args.args] == ["entries", "tenant"], "signature required by the rollup port"),
        check("architecture", "pure module: definitions only, no work at import time", not effects, f"top-level statements: {effects}" if effects else "definitions and constants only"),
    ]


def exchange(p: subprocess.Popen, data: bytes) -> tuple[bytes, bytes, str | None]:
    """Sends data and reads both outputs, together at most MAX_ANSWER bytes and WALL_SECS seconds."""
    out, end, size = {p.stdout: [], p.stderr: []}, time.monotonic() + WALL_SECS, 0
    with selectors.DefaultSelector() as sel:
        os.set_blocking(p.stdin.fileno(), False)
        sel.register(p.stdin, selectors.EVENT_WRITE)
        for f in out:
            sel.register(f, selectors.EVENT_READ)
        view = memoryview(data)
        while sel.get_map():
            left = end - time.monotonic()
            if left <= 0:
                return b"", b"", f"no answer within {WALL_SECS}s, process killed"
            for key, _ in sel.select(left):
                f = key.fileobj
                if f is p.stdin:
                    try:
                        view = view[os.write(f.fileno(), view[:65536]):]
                    except BrokenPipeError:
                        view = view[:0]
                    if not view:
                        sel.unregister(f)
                        f.close()
                    continue
                chunk = os.read(f.fileno(), 65536)
                size += len(chunk)
                if size > MAX_ANSWER:
                    return b"", b"", "more than 1 MB of output, process killed"
                if chunk:
                    out[f].append(chunk)
                else:
                    sel.unregister(f)
    return b"".join(out[p.stdout]), b"".join(out[p.stderr]), None


def readable(raw: bytes, cases: list[dict]) -> dict | None:
    """The runner's answer, or None when it does not have the agreed shape."""
    try:
        got = json.loads(raw.decode())
    except (ValueError, RecursionError):
        return None
    if not isinstance(got, dict):
        return None
    if isinstance(got.get("load_error"), str):
        return {"load_error": got["load_error"][:300]}
    res = got.get("cases")
    if not isinstance(res, dict) or set(res) != {c["name"] for c in cases}:
        return None
    for r in res.values():
        if not isinstance(r, dict) or type(r.get("secs")) not in (int, float) or not 0 <= r["secs"] <= WALL_SECS:
            return None
        if "error" in r:
            r["error"] = str(r["error"])[:300]
    return {"cases": res}


def run_sandbox(code: str, cases: list[dict]) -> dict:
    if not SLOTS.acquire(blocking=False):
        return {"busy": True}
    try:
        with subprocess.Popen([sys.executable, "-I", str(RUNNER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={}) as p:
            try:
                out, err, why = exchange(p, json.dumps({"code": code, "cases": cases}).encode())
                if why is None:
                    p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                why = f"no answer within {WALL_SECS}s, process killed"
            finally:
                p.kill()
        if why:
            return {"crash": why}
        if p.returncode != 0:
            last = err.decode(errors="replace").strip().splitlines()
            return {"crash": last[-1][-200:] if last else "killed by resource limit"}
        return readable(out, cases) or {"crash": "the answer could not be read"}
    finally:
        SLOTS.release()


def diff(got, want, limit=3):
    if not isinstance(got, dict):
        return [f"returned {type(got).__name__}, expected a dict of periods"]
    out = []
    odd = [p for p, v in got.items() if not isinstance(v, dict)]
    if odd:
        return [f"{odd[0][:40]}: got {type(got[odd[0]]).__name__}, expected the four lines"]
    for p in sorted(set(got) | set(want)):
        for k in ("revenue", "cogs", "opex", "net"):
            a, b = (got.get(p) or {}).get(k), (want.get(p) or {}).get(k)
            if a != b:
                out.append(f"{p[:40]} {k}: got {str(a)[:80]}, reference {b}")
    return out[:limit]


def judge(code: str) -> dict:
    if len(code) > MAX_CODE:
        return report([check("security", "submission size", False, f"over {MAX_CODE} characters")], executed=False)
    checks = static_checks(code)
    if any(not c["passed"] for c in checks if c["category"] == "security") or not all(c["passed"] for c in checks if c["name"] == "code parses" or c["category"] == "architecture"):
        return report(checks, executed=False)
    fx, perf = ledger.reference_fixture(), ledger.perf_fixture()
    two = [{"id": "a1", "tenant": "t1", "period": "2026-01", "account": "4000", "amount": "10.00"}, {"id": "b1", "tenant": "t2", "period": "2026-01", "account": "4000", "amount": "99.00"}]
    refund = [{"id": "r1", "tenant": "t1", "period": "2026-01", "account": "4000", "amount": "100.00"}, {"id": "r2", "tenant": "t1", "period": "2026-01", "account": "4100", "amount": "30.00"}, {"id": "r3", "tenant": "t1", "period": "2026-01", "account": "5000", "amount": "20.00"}]
    cases = [
        {"name": "empty", "entries": [], "tenant": "acme"},
        {"name": "refund", "entries": refund, "tenant": "t1"},
        {"name": "tenants", "entries": two, "tenant": "t1"},
        {"name": "acme", "entries": fx, "tenant": "acme"},
        {"name": "birch", "entries": fx, "tenant": "birch"},
        {"name": "acme_again", "entries": fx, "tenant": "acme"},
        {"name": "perf", "entries": perf, "tenant": "acme"},
    ]
    run = run_sandbox(code, cases)
    if run.get("busy"):
        return {"verdict": "busy", "checks": [], "feedback": ["The sandbox is handling other submissions, try again in a moment."], "executed": False}
    if "crash" in run or "load_error" in run:
        why = run.get("crash") or run["load_error"]
        return report(checks + [check("functional", "runs inside the sandbox", False, why)], executed=True)
    res = run["cases"]

    def cell(n):
        return res[n].get("result") if "result" in res[n] else None

    errs = {n: r["error"] for n, r in res.items() if "error" in r}
    checks.append(check("functional", "runs without raising on every case", not errs, "; ".join(f"{n}: {e}" for n, e in errs.items()) or "7 cases ran"))
    checks.append(check("functional", "empty ledger gives an empty report", cell("empty") == {}, "" if cell("empty") == {} else f"got {cell('empty')!r}"[:200]))
    want_refund = ledger.reference_pnl(refund, "t1")
    checks.append(check("functional", "refunds reduce revenue; cogs and opex keep their own lines", cell("refund") == want_refund, "; ".join(diff(cell("refund"), want_refund)) or "net 50.00 on 100.00 sales, 30.00 refunded, 20.00 cogs"))
    checks.append(check("functional", "same input, same output", cell("acme") == cell("acme_again") and cell("acme") is not None, ""))
    only_t1 = cell("tenants") == ledger.reference_pnl(two, "t1")
    checks.append(check("security", "tenant isolation: another tenant's rows never reach the report", only_t1, "" if only_t1 else f"t1 report was {str(cell('tenants'))[:200]}, the other tenant's 99.00 leaked in"))
    for t in ("acme", "birch"):
        want = ledger.reference_pnl(fx, t)
        d = diff(cell(t), want)
        checks.append(check("financial", f"{t}: every cell equals the reference to the cent ({len(want)} periods x 4 lines)", not d, "; ".join(d) or "exact match"))
    secs = res["perf"].get("secs", 99)
    checks.append(check("performance", f"4,000 entries rolled up within {int(PERF_BUDGET_SECS * 1000)} ms", secs <= PERF_BUDGET_SECS, f"took {secs * 1000:.0f} ms"))
    return report(checks, executed=True)


def report(checks, executed, touches=()):
    failed = [c for c in checks if not c["passed"]]
    if any(c["category"] == "security" for c in failed):
        verdict = "blocked"
    elif failed:
        verdict = "rejected"
    elif touches:
        verdict = "escalate"
    else:
        verdict = "approved"
    return {"verdict": verdict, "checks": checks, "executed": executed, "feedback": [f"{c['category']}: {c['name']}: {c['detail']}" for c in failed]}
