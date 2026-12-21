"""A small tool-using agent: the router picks one reviewed tool (recommend, reviewed SQL, playbook search); the model only words the answer."""

import re
import sqlite3

from plakehouse import data, lakehouse, llm
from plakehouse.recommend import Model
from plakehouse.vectors import Index

INDEX = Index(data.DOCS)


def route(q: str) -> str:
    low = q.lower()
    if re.search(r"\bU\d{3}\b", q, re.I) or re.search(r"recommend|suggest|for me|next", low):
        return "recommend"
    if any(m in low for item in lakehouse.QUESTIONS for m in item["match"]):
        return "sql"
    return "search"


def ask(db: sqlite3.Connection, q: str, user: str, visitor: str = "") -> dict:
    m = re.search(r"\bU\d{3}\b", q, re.I)
    user = m.group(0).upper() if m else user
    tool = route(q)
    trace = {"tool": tool}
    if tool == "recommend":
        res = Model(db).recommend(user, 3)
        trace.update(input={"user": user}, result=res)
        facts = "\n".join(f"[{i + 1}] {x['title']} (score {x['score']}): {x['reasons'][0]}" for i, x in enumerate(res["items"]))
        fallback = f"Top picks for {user}: " + "; ".join(x["title"] for x in res["items"]) + "."
    elif tool == "sql":
        res = lakehouse.ask(db, q)
        trace.update(input={"question": q}, result=res)
        facts = "\n".join(f"[{i + 1}] {dict(zip(res.get('columns', []), r, strict=True))}" for i, r in enumerate(res.get("rows", [])[:5]))
        fallback = "Result of the reviewed SQL statement is shown below." if res["answered"] else res["reason"]
    else:
        hits = INDEX.search(q)
        trace.update(input={"query": q}, result={"passages": hits})
        facts = "\n".join(f"[{h['rank']}] {h['title']}: {h['text']}" for h in hits)
        fallback = hits[0]["text"] if hits else "No passage in the playbook matches this question."
    model = llm.draft(q, facts, visitor) if facts else {"tier": "none", "label": "Nothing was retrieved, so the model was not asked.", "text": ""}
    return {"question": q, "trace": trace, "answer": model["text"] or fallback, "answered_by": "model" if model["text"] else "extract", "model": model}
