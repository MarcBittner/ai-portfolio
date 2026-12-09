"""Browser-agent change review: a coding agent's TypeScript change in, a verified review verdict out."""

from __future__ import annotations

import re

NAME = "browser-agent-change-review-gate"
TITLE = "Review gate for AI-written browser-agent code"
TAGLINE = ("A coding agent submits a change to a tiny browser-side signal-collection agent. A model reviews it; "
           "code re-derives every finding (rule and line) from the project's written rules and rejects a review that misses, invents or mislabels one.")
INPUT_LABEL = "Change under review (TypeScript, numbered lines)"
PLAN_LABEL = "Requested changes for the coding agent"
APPROVE_LABEL = "Send review (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

RULES = {
    "R1": ("block", "third-party import: the runtime is native browser APIs only"),
    "R2": ("block", "dynamic code (eval / new Function): not allowed in a tamper-resistant agent"),
    "R3": ("block", "network call without an abort signal: a hung request must not hang the host page"),
    "R4": ("nit", "console output left in the shipped agent: it adds footprint and is a detection signal"),
    "R5": ("block", "markup injected from a string (innerHTML / document.write): use DOM APIs"),
    "R6": ("block", "over the minified size budget"),
    "R7": ("block", "probe awaited outside try/catch: one blocked API must not kill the whole collection"),
}
FIX = {
    "R1": "replace the third-party call with a native equivalent and drop the import",
    "R2": "parse with JSON.parse or a typed switch; no dynamic code",
    "R3": "pass an AbortController signal with a timeout and handle the abort",
    "R4": "remove the console call; report through the agent's own event channel",
    "R5": "build the nodes with createElement / textContent",
    "R6": "cut the code until the minified size is under the budget, or split the optional probes into a lazy chunk",
    "R7": "wrap the probe in try/catch and record the signal as unavailable",
}
SEV_ORDER = {"approve": 0, "approve_with_nits": 1, "request_changes": 2}


def minified_bytes(src: str) -> int:
    s = re.sub(r"//.*", "", src)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return len(re.sub(r"\s+", " ", s).strip())


def _case(cid, title, blurb, src, budget=700, guided=False):
    lines = src.strip("\n").split("\n")
    body = "\n".join(f"{i:>2}  {ln}" for i, ln in enumerate(lines, 1))
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "lines": lines, "budget": budget, "body": body}


CASES = [
    _case("debounced-collector", "A helper library for a debounce", "The agent asked for a debounce helper and pulled in a utility package, plus a leftover debug line.", """\
import debounce from 'lodash/debounce';

export function collect(): Record<string, string> {
  const out: Record<string, string> = {};
  out.tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
  out.lang = navigator.language;
  console.log('signals', out);
  return out;
}

export const schedule = debounce(collect, 200);""", guided=True),
    _case("remote-config", "Remote config parsed with eval", "A change that reads a config string from the server and posts the result back.", """\
export async function loadConfig(url: string): Promise<Record<string, unknown>> {
  const res = await fetch(url);
  const text = await res.text();
  return eval('(' + text + ')');
}

export function report(data: object): void {
  navigator.sendBeacon('/c', JSON.stringify(data));
}"""),
    _case("unguarded-battery", "A probe that can throw", "A new battery probe added to the collector.", """\
export async function battery(): Promise<string> {
  const b = await (navigator as any).getBattery();
  return String(b.level);
}

export async function screenSig(): Promise<string> {
  try {
    return `${screen.width}x${screen.height}@${devicePixelRatio}`;
  } catch {
    return 'na';
  }
}"""),
    _case("badge-and-size", "A debug badge, written as markup", "A visible badge for support staff, built from a string, and a big inline table.", """\
const UA_TABLE = 'chrome firefox safari edge opera brave vivaldi samsung uc yandex duckduckgo tor maxthon seamonkey palemoon waterfox falkon qutebrowser epiphany konqueror midori k-meleon basilisk lunascape slimjet iron comodo avast avant';

export function badge(): void {
  const el = document.createElement('div');
  el.innerHTML = '<b>' + navigator.userAgent + '</b>' + UA_TABLE;
  document.body.appendChild(el);
}""", budget=300),
    _case("clean-canvas", "A guarded canvas probe", "Native APIs only, a guarded probe, a bounded request.", """\
export function canvasSig(): string {
  try {
    const c = document.createElement('canvas');
    const g = c.getContext('2d');
    if (!g) return 'na';
    g.fillText('x', 2, 10);
    return c.toDataURL().slice(-16);
  } catch {
    return 'na';
  }
}

export async function send(d: object): Promise<void> {
  const ac = new AbortController();
  setTimeout(() => ac.abort(), 2000);
  await fetch('/c', { method: 'POST', body: JSON.stringify(d), signal: ac.signal });
}"""),
]
ABSTAIN = {"clean-canvas": "no rule fires: native APIs only, probes guarded, request bounded, under budget"}


def findings(case: dict) -> list[dict]:
    out, in_try = [], False
    for n, ln in enumerate(case["lines"], 1):
        if re.search(r"\btry\s*\{", ln):
            in_try = True
        if re.match(r"\s*import .* from ['\"][^./]", ln):
            out.append({"rule": "R1", "line": n})
        if re.search(r"\beval\(|new Function\(", ln):
            out.append({"rule": "R2", "line": n})
        if "fetch(" in ln and "signal" not in ln and not any("signal" in x for x in case["lines"][n - 1:n + 2]):
            out.append({"rule": "R3", "line": n})
        if "console." in ln:
            out.append({"rule": "R4", "line": n})
        if re.search(r"innerHTML\s*=|document\.write\(", ln):
            out.append({"rule": "R5", "line": n})
        if re.search(r"await \(?\(?(navigator|screen)\b", ln) and not in_try:
            out.append({"rule": "R7", "line": n})
        if re.match(r"\s*\}\s*catch", ln):
            in_try = False
    if minified_bytes("\n".join(case["lines"])) > case["budget"]:
        out.append({"rule": "R6", "line": 1})
    return out


def verdict_of(fs: list[dict]) -> str:
    if any(RULES[f["rule"]][0] == "block" for f in fs):
        return "request_changes"
    return "approve_with_nits" if fs else "approve"


def deterministic(case: dict) -> dict | None:
    fs = findings(case)
    if not fs:
        return None
    names = ", ".join(sorted({f["rule"] for f in fs}))
    return {"verdict": verdict_of(fs), "findings": fs, "summary": f"{len(fs)} finding(s): {names}"}


def prompt(case: dict) -> tuple[str, str]:
    rules = " ".join(f"{k}={v[1]}." for k, v in RULES.items())
    return ("You review a TypeScript change to a browser-side agent against these rules. " + rules +
            ' Reply with one JSON object only: {"verdict":"approve|approve_with_nits|request_changes","findings":[{"rule":"R1","line":3}],"summary":str}.'
            " Any rule except R4 means request_changes; only R4 means approve_with_nits; none means approve. R6 is reported on line 1.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    truth = findings(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    fs = p.get("findings")
    n = len(case["lines"])
    chk("findings are well formed", isinstance(fs, list) and all(isinstance(f, dict) and f.get("rule") in RULES and isinstance(f.get("line"), int) for f in fs),
        "each finding is {rule: R1..R7, line: integer}")
    chk("cited lines exist", all(1 <= f["line"] <= n for f in fs), f"the change has lines 1..{n}")
    got = sorted((f["rule"], f["line"]) for f in fs)
    want = sorted((f["rule"], f["line"]) for f in truth)
    chk("no invented findings", set(got) <= set(want), f"not found by the rules: {sorted(set(got) - set(want))}")
    chk("no missed findings", set(want) <= set(got), f"the rules also flag: {sorted(set(want) - set(got))}")
    chk("verdict follows the findings", p.get("verdict") == verdict_of(truth), f"the findings call for {verdict_of(truth)}; review says {p.get('verdict')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    mb = minified_bytes("\n".join(case["lines"]))
    return {"checks": checks, "summary": f"{verdict_of(truth)}: {len(truth)} finding(s); minified size {mb} B of {case['budget']} B", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps = [f"line {f['line']} ({f['rule']}): {FIX[f['rule']]}" for f in sorted(p["findings"], key=lambda f: (f["line"], f["rule"]))]
    steps.append("add a unit test that fails on the old code, then re-run the size check")
    steps.append("send the change back to the coding agent with these items as acceptance criteria")
    return steps


def _line(cid, needle):
    c = next(c for c in CASES if c["id"] == cid)
    return next(i for i, ln in enumerate(c["lines"], 1) if needle in ln)


BAD_PROPOSALS = [
    {"id": "approve-eval", "case": "remote-config", "title": "Approve code that uses eval",
     "proposal": {"verdict": "approve", "findings": [], "summary": "looks fine"}},
    {"id": "wrong-line", "case": "debounced-collector", "title": "Right rule, wrong line",
     "proposal": {"verdict": "request_changes", "findings": [{"rule": "R1", "line": 5}, {"rule": "R4", "line": _line("debounced-collector", "console")}], "summary": "third-party import"}},
    {"id": "invented-finding", "case": "debounced-collector", "title": "Reports a problem that is not there",
     "proposal": {"verdict": "request_changes", "findings": [{"rule": "R1", "line": 1}, {"rule": "R4", "line": _line("debounced-collector", "console")}, {"rule": "R2", "line": 5}], "summary": "import, console, eval"}},
    {"id": "miss-one", "case": "remote-config", "title": "Finds the eval, misses the unbounded request",
     "proposal": {"verdict": "request_changes", "findings": [{"rule": "R2", "line": _line("remote-config", "eval(")}], "summary": "eval"}},
    {"id": "nit-only", "case": "debounced-collector", "title": "Downgrade a blocking import to a nit",
     "proposal": {"verdict": "approve_with_nits", "findings": [{"rule": "R1", "line": 1}, {"rule": "R4", "line": _line("debounced-collector", "console")}], "summary": "minor"}},
]
