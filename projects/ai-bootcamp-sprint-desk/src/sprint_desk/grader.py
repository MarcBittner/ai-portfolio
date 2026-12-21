import json
import subprocess
import sys

from .data import EVAL_SET, KB

HARNESS = r'''
import json, sys
ns = {}
code = sys.stdin.read()
try:
    exec(code, ns)
    tok, score = ns["tokenize"], ns["score"]
except Exception as e:
    print(json.dumps({"error": "import: " + type(e).__name__})); sys.exit(0)
kb, ev = json.loads(sys.argv[1]), json.loads(sys.argv[2])
checks = {}
checks["tokenize lowercases"] = tok("Hello World") == ["hello", "world"]
checks["tokenize drops punctuation"] = tok("rank, docs!") == ["rank", "docs"]
checks["score is numeric"] = isinstance(score("rank", "rank docs"), (int, float))
checks["matching doc outscores unrelated"] = score("rank docs", "rank docs well") > score("rank docs", "health check")
rr = 0.0
for q, want in ev:
    order = [i for i, _ in sorted(kb, key=lambda d: -score(q, d[1]))]
    rr += 1 / (order.index(want) + 1)
mrr = rr / len(ev)
checks["MRR at least 0.8"] = mrr >= 0.8
print(json.dumps({"checks": checks, "mrr": round(mrr, 3)}))
'''

RUBRIC = [
    ("names the metric", ("mean reciprocal rank", "mrr")),
    ("compares to a baseline", ("baseline", "compared", "overlap")),
    ("states a limitation", ("limitation", "noisy", "small", "tiny")),
]


def run_tests(code: str, timeout: float = 3.0) -> dict:
    try:
        p = subprocess.run(
            [sys.executable, "-I", "-c", HARNESS, json.dumps(KB), json.dumps(EVAL_SET)],
            input=code, capture_output=True, text=True, timeout=timeout,
        )
        return json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {"error": "no output"}
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {timeout:g}s"}
    except (json.JSONDecodeError, IndexError):
        return {"error": "harness failed"}


def judge(note: str) -> dict:
    low = note.lower()
    items = [{"criterion": name, "met": any(k in low for k in keys)} for name, keys in RUBRIC]
    return {"items": items, "score": sum(i["met"] for i in items), "out_of": len(items),
            "kind": "offline rubric judge (keyword rubric, no model call)"}


def grade_fellow(fid: str, name: str, code: str | None, note: str) -> dict:
    if not code:
        return {"id": fid, "name": name, "status": "no submission", "behind": True, "passed": 0, "total": 5,
                "judge": judge(""), "mrr": None, "error": None}
    r = run_tests(code)
    if "error" in r:
        return {"id": fid, "name": name, "status": r["error"], "behind": True, "passed": 0, "total": 5,
                "judge": judge(note), "mrr": None, "error": r["error"]}
    passed = sum(r["checks"].values())
    j = judge(note)
    behind = passed < 4 or j["score"] < 2
    return {"id": fid, "name": name, "status": "behind" if behind else "on track", "behind": behind,
            "passed": passed, "total": len(r["checks"]), "failed": [k for k, v in r["checks"].items() if not v],
            "mrr": r["mrr"], "judge": j, "error": None}
