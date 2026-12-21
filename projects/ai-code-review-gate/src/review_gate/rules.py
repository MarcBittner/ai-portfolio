"""The repository's conventions as executable checks. Each rule carries the reason a reviewer would give and the instruction the coding agent gets back."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .diffparse import FileDiff

PY, TS = (".py",), (".ts", ".tsx", ".js", ".jsx")
SECRET = re.compile(r"""(api[_-]?key|secret|token|passwd|password)\w*\s*[:=]\s*["'](?!example|changeme|<)[A-Za-z0-9_\-./+]{12,}["']""", re.I)


@dataclass(frozen=True)
class Rule:
    id: str
    sev: str
    kind: str
    title: str
    why: str
    fix: str
    exts: tuple[str, ...]
    pattern: re.Pattern[str] | None = None


def _r(id_, sev, kind, title, why, fix, exts, pat=None) -> Rule:
    return Rule(id_, sev, kind, title, why, fix, exts, re.compile(pat) if pat else None)


RULES: list[Rule] = [
    _r("SEC-SQL", "high", "security", "SQL built from a string", "Interpolated SQL lets a request body rewrite the query.",
       "Pass values as bound parameters (`execute(sql, params)`); never format them into the statement.", PY,
       r"""execute\w*\(\s*(f["']|["'][^"']*["']\s*(%|\+)|[^)]*\.format\()"""),
    _r("SEC-EVAL", "high", "security", "Dynamic code execution", "eval/exec on data from outside runs the caller's code.",
       "Parse the input as data (json, ast.literal_eval) instead of executing it.", PY, r"(?<![\w.])(eval|exec)\("),
    _r("SEC-SHELL", "high", "security", "Shell invoked with a string", "shell=True turns any interpolated value into a command.",
       "Pass an argument list and leave shell off.", PY, r"shell\s*=\s*True"),
    _r("SEC-TLS", "high", "security", "Certificate check disabled", "verify=False accepts any server, including an attacker's.",
       "Keep verification on; pin a CA bundle if the server is private.", PY, r"verify\s*=\s*False"),
    _r("SEC-PICKLE", "high", "security", "Unpickling untrusted bytes", "pickle.loads runs code embedded in the payload.",
       "Use json or a schema-validated format.", PY, r"pickle\.loads?\("),
    _r("SEC-XSS", "high", "security", "Raw HTML written to the page", "Unescaped user text in innerHTML is script injection.",
       "Render text nodes; if markup is required, sanitise it with the project's sanitiser first.", TS,
       r"dangerouslySetInnerHTML|\.innerHTML\s*="),
    _r("SEC-EVALJS", "high", "security", "Dynamic code execution", "eval and new Function run strings as code.",
       "Parse as JSON or dispatch through a lookup table.", TS, r"\beval\(|new Function\("),
    _r("SEC-SECRET", "high", "security", "Credential in source", "A committed token is a leaked token; rotation then costs more than the change.",
       "Read it from the environment and add the name to the config docs.", PY + TS),
    _r("COR-EXCEPT", "medium", "correctness", "Errors swallowed", "A bare or blanket except that passes hides the failure the change was meant to handle.",
       "Catch the specific exception, log it, and re-raise or return a typed error.", PY),
    _r("COR-MUTDEF", "medium", "correctness", "Mutable default argument", "The default is shared by every call, so one caller's data leaks into the next.",
       "Default to None and create the container inside the function.", PY, r"def \w+\(.*=\s*(\[\]|\{\}|set\(\))"),
    _r("COR-TSIGNORE", "medium", "correctness", "Type check silenced", "@ts-ignore hides the error the compiler found.",
       "Fix the type, or narrow it with a guard and a comment saying why.", TS, r"@ts-ignore|@ts-nocheck"),
    _r("COR-ANY", "low", "correctness", "Cast to any", "`as any` removes the checks the rest of the file relies on.",
       "Use the real type or `unknown` with a guard.", TS, r"\bas any\b"),
    _r("TST-SKIP", "high", "tests", "Test disabled", "A skipped test is a failing test nobody sees.",
       "Fix the test or the code; if it is truly flaky, quarantine it with an issue number and an owner.", TS,
       r"\b(it|test|describe)\.skip\(|\bxit\(|\bxdescribe\("),
    _r("TST-REMOVED", "high", "tests", "Tests removed", "The change deletes more tests than it adds, which is how a regression gets through.",
       "Restore the removed tests or explain in the change why each is obsolete.", PY + TS),
    _r("TST-MISSING", "medium", "tests", "Behaviour change without a test", "Ten or more new source lines and no test file in the change.",
       "Add tests that fail on the old code and pass on the new.", PY + TS),
    _r("TST-CLAIM", "medium", "tests", "Claimed tests not in the change", "The agent says it added tests; the diff has none.",
       "Add them, or correct the claim.", PY + TS),
    _r("DOC-PUBLIC", "low", "docs", "Public function undocumented", "New public functions without a docstring or JSDoc are invisible to the next engineer and the next agent.",
       "Add a one-line docstring or JSDoc saying what it returns and when it fails.", PY + TS),
    _r("SIZE", "medium", "process", "Change too large to review", "Over 400 changed lines; review quality drops sharply past that.",
       "Split into steps that each pass the gate.", PY + TS),
]
BY_ID = {r.id: r for r in RULES}
OWNED = ("auth/", "migrations/", "billing/", ".github/")


def is_test(path: str) -> bool:
    p = path.lower()
    return "test" in p.rsplit("/", 1)[-1] or "/tests/" in "/" + p or "__tests__" in p or ".spec." in p


def _hit(rule: str, path: str, line: int | None, text: str = "") -> dict:
    r = BY_ID[rule]
    return {"rule": rule, "sev": r.sev, "kind": r.kind, "title": r.title, "why": r.why, "fix": r.fix, "path": path, "line": line, "text": text.strip()[:140]}


def _is_def_py(text: str) -> bool:
    return bool(re.match(r"\s*(async\s+)?def [a-z]\w*\(", text))


def check(files: list[FileDiff], claims: list[str]) -> list[dict]:
    out: list[dict] = []
    for f in files:
        ext = "." + f.path.rsplit(".", 1)[-1] if "." in f.path else ""
        if ext not in PY + TS:
            continue
        for i, (n, text) in enumerate(f.added):
            for r in RULES:
                if r.pattern and ext in r.exts and r.pattern.search(text):
                    out.append(_hit(r.id, f.path, n, text))
            if SECRET.search(text):
                out.append(_hit("SEC-SECRET", f.path, n, re.sub(r"[\"'][^\"']{12,}[\"']", '"<redacted>"', text)))
            if ext in PY and re.match(r"\s*except(\s+Exception)?\s*:\s*$", text):
                nxt = f.added[i + 1][1].strip() if i + 1 < len(f.added) else ""
                if re.fullmatch(r"(pass|\.\.\.|continue)", nxt) or text.strip() == "except:":
                    out.append(_hit("COR-EXCEPT", f.path, n, text))
            if not is_test(f.path):
                if ext in PY and _is_def_py(text):
                    nxt = f.added[i + 1][1].strip() if i + 1 < len(f.added) else ""
                    if not nxt.startswith(('"""', "'''", 'r"""')):
                        out.append(_hit("DOC-PUBLIC", f.path, n, text))
                if ext in TS and re.match(r"\s*export (async )?(function|const) [a-z]\w*", text):
                    prev = f.added[i - 1][1].strip() if i else ""
                    if not (prev.endswith("*/") or prev.startswith(("/**", "*"))):
                        out.append(_hit("DOC-PUBLIC", f.path, n, text))
        if is_test(f.path):
            mark = re.compile(r"^\s*(def test_|it\(|test\()")
            gone = sum(bool(mark.match(t)) for t in f.removed)
            new = sum(bool(mark.match(t)) for _, t in f.added)
            if gone > new:
                out.append(_hit("TST-REMOVED", f.path, None, f"{gone} test(s) removed, {new} added"))
    code = [f for f in files if not is_test(f.path) and f.path.rsplit(".", 1)[-1] in ("py", "ts", "tsx", "js", "jsx")]
    tests = [f for f in files if is_test(f.path)]
    if code and not tests:
        if sum(len(f.added) for f in code) >= 10:
            out.append(_hit("TST-MISSING", code[0].path, None, f"{sum(len(f.added) for f in code)} source lines added, no test file"))
        if any("test" in c.lower() for c in claims):
            out.append(_hit("TST-CLAIM", code[0].path, None, "claims: " + "; ".join(claims)))
    total = sum(len(f.added) + len(f.removed) for f in files)
    if total > 400:
        out.append(_hit("SIZE", files[0].path, None, f"{total} changed lines"))
    seen, uniq = set(), []
    for h in out:
        k = (h["rule"], h["path"], h["line"])
        if k not in seen:
            seen.add(k)
            uniq.append(h)
    return uniq
