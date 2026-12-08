"""Code decides, model narrates: the model writes the prose, code checks it. A draft
is kept only if every cell it cites exists, it cites at least one, and every number
in it appears in the evidence. Otherwise the deterministic text is shown, labelled."""

from __future__ import annotations

import json
import re

from pipewatch import llm
from pipewatch.query import COLUMNS, QueryError, validate

SYSTEM = ("You are an on-call assistant for an event-ingestion pipeline. Write 2 short "
          "sentences summarising the investigation for an engineer. Sentence one names the "
          "cause and its value exactly as given, for example the partition, node or producer "
          "version. Use only the facts and numbers given. End each sentence with the id of "
          "the evidence cell it rests on, written like [c1].")
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def facts(inv: dict) -> str:
    c = inv["conclusion"]
    lines = [f"Alert: {inv['alert']['stage']} {inv['alert']['signal']}.",
             f"Verdict: {c['verdict']}; cause: {c['cause'].replace('_', ' ')}"
             + (f", {c['dimension']} = {c['value']}." if c["value"] else ".")]
    cited = set(c["evidence"])
    for cell in inv["cells"]:
        if cell["id"] in cited and cell["kind"] != "skill":
            lines.append(f"[{cell['id']}] {cell['finding']}")
    return "\n".join(lines)


def deterministic(inv: dict) -> str:
    c = inv["conclusion"]
    cites = " ".join(f"[{e}]" for e in c["evidence"])
    return f"{c['headline']} Evidence: {cites}."


def check(text: str, inv: dict) -> str | None:
    ids = {cell["id"] for cell in inv["cells"]}
    cited = re.findall(r"\[(c\d+)\]", text)
    if not cited:
        return "it cited no evidence cell"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited cells that do not exist ({', '.join(bad)})"
    value = inv["conclusion"].get("value")
    if value and value.lower() not in text.lower():
        return f"it never named the cause value ({value})"
    allowed = set(_NUM.findall(facts(inv))) | {"2", "3"}
    stray = [n for n in _NUM.findall(re.sub(r"\[c\d+\]", "", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the evidence ({stray[0]})"
    return None


def narrate(inv: dict, visitor: str = "") -> dict:
    base = {"deterministic": deterministic(inv)}
    try:
        r = llm.chat(SYSTEM, facts(inv), visitor=visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": base["deterministic"], "source": "deterministic",
                "label": f"Deterministic summary: no model answered ({exc}).", "detail": str(exc)}
    problem = check(r["text"], inv)
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    if problem:
        return {**base, "text": base["deterministic"], "source": "rejected",
                "label": f"Model draft rejected because {problem}. Showing the "
                         "deterministic summary.", "model": tier, "draft": r["text"]}
    return {**base, "text": r["text"].strip(), "source": "model", "model": tier,
            "label": f"Written by {tier}; checked against the evidence cells."}


ASK_SYSTEM = ('Translate the question into one JSON query. Keys: calc (count, '
              'drop_rate, dup_rate, p50, p95, avg), window (baseline, incident, all), group_by '
              '(list of columns), where (list of {"col","op","val"}), limit, min_n. Columns: '
              + ", ".join(COLUMNS) + ". Reply with JSON only.")


def keyword_query(question: str, stage: str) -> dict:
    q = question.lower()
    calc = ("dup_rate" if re.search(r"dup|twice|double|replay", q)
            else "drop_rate" if re.search(r"drop|lost|dead|error|fail|throttl", q)
            else "p95" if re.search(r"lag|slow|late|stale|latency|p95|fresh", q) else "count")
    names = ("project_id", "project", "producer_version", "sdk", "release", "druid_node",
             "node", "partition", "region", "job", "dag", "infra_rev", "pulumi")
    group = [d for d in names if d in q][:1]
    alias = {"project": "project_id", "sdk": "producer_version", "release": "producer_version",
             "node": "druid_node", "dag": "job", "pulumi": "infra_rev"}
    where = [{"col": "stage", "op": "=", "val": stage}]
    window = "baseline" if "before" in q or "baseline" in q else "incident"
    return {"calc": calc, "window": window, "where": where,
            "group_by": [alias.get(g, g) for g in group], "limit": 5, "min_n": 5 if group else 1}


def ask(question: str, stage: str, visitor: str = "") -> dict:
    fallback = keyword_query(question, stage)
    try:
        r = llm.chat(ASK_SYSTEM, f"Stage: {stage}. Question: {question}",
                     visitor=visitor, max_tokens=120)
        m = re.search(r"\{.*\}", r["text"], re.S)
        spec = validate(json.loads(m.group(0))) if m else None
        if spec is None:
            raise QueryError("no JSON in reply")
        tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
        return {"spec": spec, "source": "model", "label": f"Query written by {tier}; "
                "validated against the column list."}
    except (llm.GatewayUnavailable, QueryError, ValueError, KeyError, TypeError) as exc:
        return {"spec": validate(fallback), "source": "keywords",
                "label": "Query written by the keyword translator "
                         f"(model reply unusable: {exc})."}
