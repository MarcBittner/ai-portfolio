"""Code decides, model narrates and proposes; code checks. A summary draft is kept only if
every cell it cites exists and every number in it appears in the evidence. A model-proposed
index is kept only if the plan analyzer agrees it works. Otherwise the deterministic
answer is shown and the label says why."""

from __future__ import annotations

import json
import re

from dbra import llm, planner
from dbra.fleet import QUERIES, TABLES

SYSTEM = ("You are an on-call database reliability engineer. Write 2 or 3 short sentences "
          "summarising the investigation. Use only the facts and numbers given. Cite the "
          "evidence cell ids in square brackets, like [c3].")
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
INDEX_SYSTEM = ('You propose one PostgreSQL index for a slow query. Reply with JSON only: '
                '{"columns": ["col1", "col2"]}. Use only columns of the table.')
ACCEPT_WITHIN = 1.5


def facts(inv: dict) -> str:
    c = inv["conclusion"]
    lines = [f"Alert: {inv['alert']['host']} {inv['alert']['signal']}.",
             f"Verdict: {c['verdict']}; cause: {c['cause']}."]
    lines += [f"[{cell['id']}] {cell['finding']}" for cell in inv["cells"]]
    return "\n".join(lines)


def deterministic(inv: dict) -> str:
    c = inv["conclusion"]
    return f"{c['headline']} Evidence: {' '.join(f'[{e}]' for e in c['evidence'])}."


def check(text: str, inv: dict) -> str | None:
    ids = {cell["id"] for cell in inv["cells"]}
    cited = re.findall(r"\[(c\d+)\]", text)
    if not cited:
        return "it cited no evidence cell"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited cells that do not exist ({', '.join(bad)})"
    allowed = set(_NUM.findall(facts(inv))) | {"2", "3"}
    stray = [n for n in _NUM.findall(re.sub(r"\[c\d+\]", "", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the evidence ({stray[0]})"
    return None


def _tier(r: dict) -> str:
    return f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")


def narrate(inv: dict, visitor: str = "") -> dict:
    base = {"deterministic": deterministic(inv)}
    try:
        r = llm.chat(SYSTEM, facts(inv), visitor=visitor, max_tokens=140)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": base["deterministic"], "source": "deterministic",
                "label": f"Deterministic summary: no model answered ({exc}).", "detail": str(exc)}
    problem = check(r["text"], inv)
    if problem:
        return {**base, "text": base["deterministic"], "source": "rejected",
                "label": f"Model draft rejected because {problem}. Showing the "
                         "deterministic summary.", "model": _tier(r), "draft": r["text"]}
    return {**base, "text": r["text"].strip(), "source": "model", "model": _tier(r),
            "label": f"Written by {_tier(r)}; checked against the evidence cells."}


def parse_columns(text: str) -> list[str]:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in the reply")
    cols = json.loads(m.group(0)).get("columns")
    if not isinstance(cols, list) or not all(isinstance(c, str) for c in cols):
        raise ValueError("columns must be a list of names")
    return [c.strip().lower() for c in cols][:4]


def advise_index(fingerprint: str, visitor: str = "") -> dict:
    q = QUERIES[fingerprint]
    best = planner.recommend(fingerprint)
    det = {"columns": best["columns"], "gain": best["gain"], "after": best["after"],
           "before": best["before"]}
    t = TABLES[q["table"]]
    existing = "; ".join(", ".join(i["cols"]) for i in t["indexes"])
    prompt = (f"Table {q['table']} columns: {', '.join(t['n_distinct'])}. "
              f"Existing indexes: {existing}. Slow query: {q['sql']}")
    try:
        r = llm.chat(INDEX_SYSTEM, prompt, visitor=visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        return {"source": "deterministic", **det, "detail": str(exc),
                "label": f"Index chosen by plan analysis: no model answered ({exc})."}
    try:
        cols = parse_columns(r["text"])
        ev = planner.evaluate_index(q["table"], q, cols)
        if ev["already_covered_by"]:
            raise ValueError(f"already covered by {ev['already_covered_by']}")
        if ev["after"]["cost"] > ACCEPT_WITHIN * best["after"]["cost"]:
            raise ValueError(f"plan analysis shows only {ev['gain']}x, the best index "
                             f"gives {best['gain']}x")
    except (ValueError, planner.PlanError) as exc:
        return {"source": "rejected", **det, "model": _tier(r), "proposed": r["text"],
                "label": f"Model proposal rejected: {exc}. Using the plan-analysis index."}
    return {"source": "model", "columns": cols, "gain": ev["gain"], "after": ev["after"],
            "before": ev["before"], "model": _tier(r),
            "label": f"Proposed by {_tier(r)}; plan analysis confirms it is {ev['gain']}x "
                     "cheaper."}
