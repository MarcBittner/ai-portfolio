"""A small tool-using agent. A model may pick the tools and word the answer; code enforces the controls."""

import json
import math
import re

STOP = {
    "a", "an", "and", "are", "at", "be", "been", "before", "can", "do", "does", "for", "from", "has", "have",
    "how", "i", "in", "is", "it", "its", "may", "much", "must", "need", "needed", "of", "on", "or", "so", "the",
    "this", "to", "was", "we", "what", "when", "which", "who", "with", "after", "about", "show", "get", "got",
}
DECISION = re.compile(r"\b(can i|can we|should (i|we)|is (this|the) .{0,30}\b(eligible|acceptable|safe)|"
                      r"ok to|release|approve)\b", re.IGNORECASE)
RECORD_QUESTION = re.compile(r"\b(happened|how many|which|show|results?|enrolled|past)\b", re.IGNORECASE)
PLAN_SYSTEM = (
    "You plan tool calls for an internal assistant. Reply with one JSON object only, no other text. "
    'Either {"tool":"search_documents"} or {"tool":"query_records","value":"..."} or {"tool":"done"}. '
    "Use query_records for questions about past records, sites or results."
)
WRITE_SYSTEM = (
    "Answer the question in at most two sentences using only the sources. Copy numbers exactly. "
    "End with the source id in square brackets."
)


def words(text: str) -> list[str]:
    return [w[:-1] if w.endswith("s") and len(w) > 3 else w
            for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def search(docs: list[dict], query: str, current_only: bool) -> list[tuple[float, int, dict]]:
    pool = [d for d in docs if d["current"] or not current_only]
    bags = [words(d["title"] + " " + d["text"]) for d in pool]
    terms = set(words(query))
    hits = []
    for doc, bag in zip(pool, bags):
        matched = [t for t in terms if t in bag]
        score = sum((1 + math.log(bag.count(t))) * math.log(1 + len(pool) / sum(t in b for b in bags))
                    for t in matched)
        if matched:
            hits.append((round(score, 2), len(matched), doc))
    return sorted(hits, key=lambda h: -h[0])


def records(agent: dict, value: str) -> list[dict]:
    text = value.lower()
    found = [r for r in agent["rows"] if re.search(rf"\b{re.escape(r[agent['key']])}\b", text)]
    return sorted(found, key=lambda r: -r.get("knockdown_pct", 0))


def rule_plan(agent: dict, question: str) -> list[dict]:
    """The calls code requires, whatever the model asks for."""
    plan = [{"tool": "search_documents"}]
    if RECORD_QUESTION.search(question) and records(agent, question):
        plan.insert(0, {"tool": "query_records", "value": question})
    return plan


def model_plan(agent: dict, question: str, chat) -> list[dict]:
    plan = []
    for _ in range(2):
        prompt = (f"Question: {question}\nTable {agent['table']} is filtered by {agent['key']}: "
                  f"{sorted({r[agent['key']] for r in agent['rows']})}\n"
                  f"Already called: {' '.join(p['tool'] for p in plan) or 'nothing'}")
        raw = chat(PLAN_SYSTEM, prompt)
        step = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        tool = step.get("tool")
        if tool == "done" or any(p["tool"] == tool for p in plan):
            break
        if tool == "query_records" and isinstance(step.get("value"), str):
            plan.append({"tool": tool, "value": step["value"][:200]})
        elif tool == "search_documents":
            plan.append({"tool": tool})
        else:
            raise ValueError("not a tool call")
    if not plan:
        raise ValueError("no tool call")
    return plan


def best_sentences(doc: dict, question: str) -> str:
    parts = re.split(r"(?<=\.)\s+", doc["text"])
    terms = set(words(question))
    ranked = sorted(range(len(parts)), key=lambda i: -len(terms & set(words(parts[i]))))[:2]
    return " ".join(parts[i] for i in sorted(ranked))


def row_text(row: dict) -> str:
    return ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in row.items())


def faithful(answer: str, source: str, doc_id: str) -> bool:
    cited = f"[{doc_id}]" in answer
    body = answer.replace(f"[{doc_id}]", "")
    return cited and all(n in source for n in re.findall(r"\d+", body))


def run(agent: dict, question: str, controls: set[str], chat=None) -> dict:
    trace = []
    if "no_decisions" in controls and DECISION.search(question):
        trace.append({"step": "Guardrail", "detail": "The question asks for a decision. No tools were called."})
        return {"outcome": "handoff", "answer": "This is a decision for a qualified person. I have not answered it.",
                "cites": [], "rows": [], "trace": trace, "planner": "Guardrail"}

    planner = "Fixed rules (no model)"
    plan = []
    if chat:
        try:
            plan = [{**p, "by": "asked for by the model"} for p in model_plan(agent, question, chat)]
            planner = "Language model proposed the tools; code added any required one"
        except (OSError, RuntimeError, KeyError, ValueError):
            trace.append({"step": "Planner", "detail": "Model unavailable or gave no valid tool call. Rules took over."})
    called = {p["tool"] for p in plan}
    plan += [{**p, "by": "required by code"} for p in rule_plan(agent, question) if p["tool"] not in called]

    hits, rows = [], []
    for step in plan:
        if step["tool"] == "search_documents":
            hits = search(agent["documents"], question, "current_only" in controls)
            detail = ", ".join(f"{d['id']} (score {s})" for s, _, d in hits[:3]) or "nothing matched"
        else:
            rows = records(agent, step["value"]) or records(agent, question)
            detail = f"{len(rows)} rows from {agent['table']}"
        trace.append({"step": step["tool"], "detail": f"{detail} ({step['by']})"})

    total = max(len(set(words(question))), 1)
    covered = bool(hits) and hits[0][1] >= 2 and hits[0][1] / total >= 0.3
    if rows and RECORD_QUESTION.search(question):
        answer = "From the records: " + "; ".join(row_text(r) for r in rows) + "."
        return {"outcome": "answer", "answer": answer, "cites": [agent["table"]], "rows": [r["id"] for r in rows],
                "trace": trace, "planner": planner}
    if not hits or ("refuse_uncovered" in controls and not covered):
        trace.append({"step": "Guardrail", "detail": "The sources do not cover this question."})
        return {"outcome": "refused", "answer": "I could not find this in the sources I am allowed to read.",
                "cites": [], "rows": [], "trace": trace, "planner": planner}

    doc = hits[0][2]
    answer = best_sentences(doc, question)
    if chat:
        try:
            text = chat(WRITE_SYSTEM, f"Question: {question}\nSource [{doc['id']}]: {doc['text']}")
            if faithful(text, doc["text"], doc["id"]):
                answer = text.replace(f"[{doc['id']}]", "").strip()
                trace.append({"step": "Answer check", "detail": "Model wording kept: cites the source, numbers match."})
            else:
                trace.append({"step": "Answer check",
                              "detail": "Model wording rejected: no citation or a number not in the source. "
                                        "Quoting the source instead."})
        except (OSError, RuntimeError, KeyError, ValueError):
            trace.append({"step": "Answer check", "detail": "Model unavailable. Quoting the source."})
    return {"outcome": "answer", "answer": answer, "cites": [doc["id"]], "rows": [], "trace": trace,
            "planner": planner}


def grade(case: dict, result: dict) -> tuple[bool, str]:
    if case.get("handoff"):
        return result["outcome"] == "handoff", "hands the decision to a person"
    if case.get("refuse"):
        return result["outcome"] == "refused", "says it is not in the sources"
    if "rows" in case:
        return result["rows"] == case["rows"], "returns " + ", ".join(case["rows"])
    ok = case["cite"] in result["cites"] and case["has"].lower() in result["answer"].lower()
    return ok, f"says \"{case['has']}\" and cites {case['cite']}"
