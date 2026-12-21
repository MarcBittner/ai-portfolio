"""Labelled snippets, written next to the rules: a regression gate, not evidence about unseen code."""
from __future__ import annotations

from . import gate


def _d(path: str, *lines: str) -> str:
    return f"--- a/{path}\n+++ b/{path}\n@@ -1,1 +1,{len(lines)} @@\n" + "\n".join("+" + x for x in lines) + "\n"


CASES: list[tuple[str, str, set[str]]] = [
    ("sql format", _d("a.py", 'cur.execute("SELECT * FROM t WHERE a=%s" % a)'), {"SEC-SQL"}),
    ("sql bound", _d("a.py", 'cur.execute("SELECT * FROM t WHERE a = ?", (a,))'), set()),
    ("sql .format", _d("a.py", 'db.execute("DELETE FROM t WHERE id={}".format(i))'), {"SEC-SQL"}),
    ("eval", _d("a.py", "value = eval(raw)"), {"SEC-EVAL"}),
    ("literal_eval", _d("a.py", "value = ast.literal_eval(raw)"), set()),
    ("shell", _d("a.py", "subprocess.run(cmd, shell=True)"), {"SEC-SHELL"}),
    ("arg list", _d("a.py", "subprocess.run(['ls', d])"), set()),
    ("tls off", _d("a.py", "requests.get(u, verify=False)"), {"SEC-TLS"}),
    ("pickle", _d("a.py", "obj = pickle.loads(body)"), {"SEC-PICKLE"}),
    ("secret py", _d("a.py", 'API_KEY = "sk_live_abcdef1234567890"'), {"SEC-SECRET"}),
    ("secret placeholder", _d("a.py", 'API_KEY = "changeme"'), set()),
    ("env secret", _d("a.py", 'API_KEY = os.environ["API_KEY"]'), set()),
    ("bare except", _d("a.py", "try:", "    run()", "except:", "    pass"), {"COR-EXCEPT"}),
    ("typed except", _d("a.py", "try:", "    run()", "except KeyError:", "    log()"), set()),
    ("mutable default", _d("a.py", "def f(x, seen=[]):", '    """Doc."""'), {"COR-MUTDEF"}),
    ("innerHTML", _d("a.ts", "el.innerHTML = text;"), {"SEC-XSS"}),
    ("textContent", _d("a.ts", "el.textContent = text;"), set()),
    ("eval ts", _d("a.ts", "const v = eval(s);"), {"SEC-EVALJS"}),
    ("ts-ignore", _d("a.ts", "// @ts-ignore", "foo(1);"), {"COR-TSIGNORE"}),
    ("as any", _d("a.ts", "const v = x as any;"), {"COR-ANY"}),
    ("skip", _d("a.test.ts", "it.skip('x', () => {});"), {"TST-SKIP"}),
    ("docless export", _d("a.ts", "export function make() {", "  return 1;", "}"), {"DOC-PUBLIC"}),
    ("documented export", _d("a.ts", "/** Makes one. */", "export function make() {", "  return 1;", "}"), set()),
    ("private helper", _d("a.py", "def _helper(x):", "    return x"), set()),
]


def run() -> dict:
    rows, miss, extra, clean_fp, clean_n = [], 0, 0, 0, 0
    for name, diff, want in CASES:
        got = {f["rule"] for f in gate.review(diff)["findings"]}
        ok = got == want
        miss += len(want - got)
        extra += len(got - want)
        if not want:
            clean_n += 1
            clean_fp += bool(got)
        rows.append({"case": name, "expected": sorted(want), "got": sorted(got), "ok": ok})
    return {"cases": len(CASES), "exact": sum(r["ok"] for r in rows), "missed": miss, "extra": extra, "clean_cases": clean_n,
            "clean_flagged": clean_fp, "gate_passes": miss == 0 and extra == 0, "rows": rows}
