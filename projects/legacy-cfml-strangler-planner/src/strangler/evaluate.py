"""Eval on labelled CFML snippets (written separately from the five sample modules) and on fixed
model drafts the output check must accept or reject. Offline: no model is called."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from strangler import cfml, port

CASES: list[dict] = [
    {"id": "bound-select", "src": '<cfquery name="q">SELECT plan_name FROM plans WHERE state = <cfqueryparam value="#url.s#" cfsqltype="cf_sql_varchar"></cfquery>',
     "kinds": {}, "classes": []},
    {"id": "interp-id", "src": '<cfquery name="q">SELECT agent_name FROM agents WHERE agent_id = #url.id#</cfquery>',
     "kinds": {"sql-injection": 1}, "classes": []},
    {"id": "interp-quoted-two", "src": "<cfquery name=\"q\">SELECT amount FROM commissions WHERE month = '#url.m#' AND agent_id = #url.a#</cfquery>",
     "kinds": {"sql-injection": 2}, "classes": []},
    {"id": "top-nolock", "src": '<cfquery name="q">SELECT TOP 5 plan_name FROM dbo.plans WITH (NOLOCK)</cfquery>',
     "kinds": {"tsql-construct": 3}, "classes": []},
    {"id": "phi-select", "src": '<cfquery name="q">SELECT icd10_code FROM member_diagnoses WHERE member_id = <cfqueryparam value="#url.m#" cfsqltype="cf_sql_integer"></cfquery>',
     "kinds": {}, "classes": ["PHI"]},
    {"id": "phi-log", "src": '<cfquery name="q">SELECT ssn FROM members WHERE member_id = <cfqueryparam value="#url.m#" cfsqltype="cf_sql_integer"></cfquery><cflog text="lookup #q.ssn#">',
     "kinds": {"sensitive-in-log": 1}, "classes": ["PHI"]},
    {"id": "log-harmless", "src": '<cfquery name="q">SELECT ssn FROM members WHERE member_id = <cfqueryparam value="#url.m#" cfsqltype="cf_sql_integer"></cfquery><cflog text="lookup done">',
     "kinds": {}, "classes": ["PHI"]},
    {"id": "pci-update", "src": '<cfquery name="q">UPDATE payments SET cvv = <cfqueryparam value="#form.c#" cfsqltype="cf_sql_varchar"> WHERE payment_id = <cfqueryparam value="#form.p#" cfsqltype="cf_sql_integer"></cfquery>',
     "kinds": {}, "classes": ["PCI"]},
    {"id": "pci-and-phi", "src": '<cfquery name="q">SELECT m.dob, p.card_exp FROM members m JOIN payments p ON p.member_id = m.member_id</cfquery>',
     "kinds": {}, "classes": ["PCI", "PHI"]},
    {"id": "proc", "src": '<cfstoredproc procedure="dbo.sp_Rebill" datasource="x"><cfprocparam value="#form.m#" cfsqltype="cf_sql_integer"></cfstoredproc>',
     "kinds": {"stored-proc": 1}, "classes": []},
    {"id": "identity-getdate", "src": '<cfquery name="q">INSERT INTO commissions (agent_id, month, amount) VALUES (<cfqueryparam value="#form.a#" cfsqltype="cf_sql_integer">, GETDATE(), <cfqueryparam value="#form.x#" cfsqltype="cf_sql_numeric">)</cfquery><cfquery name="i">SELECT @@IDENTITY AS id</cfquery>',
     "kinds": {"tsql-construct": 2}, "classes": []},
    {"id": "pii-star", "src": '<cfquery name="q">SELECT * FROM agents</cfquery>',
     "kinds": {}, "classes": ["PII"]},
    {"id": "pii-join-interp", "src": '<cfquery name="q">SELECT a.email FROM agents a WHERE a.npn = \'#url.n#\'</cfquery>',
     "kinds": {"sql-injection": 1}, "classes": ["PII"]},
]

SQL = "SELECT plan_name FROM plans WHERE state = $1 LIMIT 20"
GOOD = 'router.get("/q", async (req, res) => {\n  const { state } = req.query;\n  const { rows } = await pool.query("SELECT plan_name FROM plans WHERE state = $1 LIMIT 20", [state]);\n  res.json(rows);\n});'
DRAFTS: list[dict] = [
    {"id": "good", "text": GOOD, "reject": None},
    {"id": "fenced-good", "text": "```ts\n" + GOOD + "\n```", "reject": None},
    {"id": "interpolated", "text": 'const { rows } = await pool.query(`SELECT plan_name FROM plans WHERE state = ${state} LIMIT 20`);', "reject": "string interpolation"},
    {"id": "no-query", "text": "router.get('/q', (req, res) => res.json([]));", "reject": "pool.query"},
    {"id": "dropped-placeholder", "text": 'const { state } = req.query; await pool.query("SELECT plan_name FROM plans LIMIT 20", [state]);', "reject": "placeholder"},
    {"id": "unused-param", "text": 'await pool.query("SELECT plan_name FROM plans WHERE state = $1 LIMIT 20", [req.query.s]);', "reject": "parameter state"},
    {"id": "logs-ssn", "text": GOOD.replace("res.json", "console.log(state, ssn); res.json"), "reject": "sensitive field ssn"},
    {"id": "logs-request", "text": GOOD.replace("res.json", "console.log(req.query); res.json"), "reject": "logs request data"},
]


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float]:
    return (tp / (tp + fp) if tp + fp else 1.0, tp / (tp + fn) if tp + fn else 1.0)


def evaluate() -> dict:
    kinds: dict[str, list[int]] = {}
    classes: dict[str, list[int]] = {}
    wrong: list[str] = []
    for c in CASES:
        r = cfml.scan(c["src"])
        got = Counter(f["kind"] for f in r["findings"])
        for k in set(got) | set(c["kinds"]):
            tp = min(got[k], c["kinds"].get(k, 0))
            row = kinds.setdefault(k, [0, 0, 0])
            row[0] += tp
            row[1] += got[k] - tp
            row[2] += c["kinds"].get(k, 0) - tp
        for k in set(r["classes"]) | set(c["classes"]):
            row = classes.setdefault(k, [0, 0, 0])
            a, b = k in r["classes"], k in c["classes"]
            row[0] += a and b
            row[1] += a and not b
            row[2] += b and not a
        if dict(got) != c["kinds"] or r["classes"] != c["classes"]:
            wrong.append(c["id"])
    drafts_ok = 0
    for d in DRAFTS:
        problem = port.check(d["text"], SQL, ["state"])
        ok = problem is None if d["reject"] is None else (problem is not None and d["reject"] in problem)
        drafts_ok += ok
        if not ok:
            wrong.append("draft:" + d["id"])
    scan_rows = {**{f"finding:{k}": v for k, v in sorted(kinds.items())},
                 **{f"data class:{k}": v for k, v in sorted(classes.items())}}
    rows = {k: {"tp": v[0], "fp": v[1], "fn": v[2], "precision": _prf(*v)[0], "recall": _prf(*v)[1]}
            for k, v in scan_rows.items()}
    return {"cases": len(CASES), "drafts": len(DRAFTS), "drafts_correct": drafts_ok, "rows": rows,
            "wrong": wrong, "passed": not wrong}


def table(rep: dict) -> str:
    lines = ["| class | TP | FP | FN | precision | recall |", "|---|---|---|---|---|---|"]
    lines += [f"| {k} | {v['tp']} | {v['fp']} | {v['fn']} | {v['precision']:.2f} | {v['recall']:.2f} |"
              for k, v in rep["rows"].items()]
    lines.append("")
    lines.append(f"Model-draft check: {rep['drafts_correct']} of {rep['drafts']} fixed drafts handled correctly "
                 "(good ones kept, unsafe ones rejected for the stated reason).")
    lines.append(f"Result: {'PASS' if rep['passed'] else 'FAIL: ' + ', '.join(rep['wrong'])} "
                 f"over {rep['cases']} labelled snippets.")
    return "\n".join(lines)


if __name__ == "__main__":
    rep = evaluate()
    out = table(rep)
    print(out)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(
            "# Eval report\n\nRegenerate with `./run.sh eval`.\n\n" + out + "\n")
    sys.exit(0 if rep["passed"] else 1)
