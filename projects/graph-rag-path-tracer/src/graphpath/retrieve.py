"""Two ways to answer the same question: top-k text retrieval over the notes, and a Cypher query
over the graph (written by the model or by the rule planner). Code checks both against the graph."""

import math
import re
from collections import Counter

from . import cypher, graph, llm

TARGET_WORDS = {"Product": ("product", "products", "machine", "machines"), "Customer": ("customer", "customers", "account", "accounts"),
                "Component": ("component", "components", "part", "parts"), "Supplier": ("supplier", "suppliers", "vendor", "vendors"),
                "Region": ("region", "regions", "country", "countries", "where")}
STOP = {"the", "a", "an", "of", "for", "is", "are", "if", "which", "what", "does", "do", "on", "to", "in", "from", "and", "who", "its", "any"}
TOK = re.compile(r"[a-z0-9-]+")


def _tokens(text: str) -> list[str]:
    return [t for t in TOK.findall(text.lower()) if t not in STOP]


_DF = Counter(t for d in graph.DOCS for t in set(_tokens(d["text"])))


def target_label(question: str) -> str | None:
    words = TOK.findall(question.lower())
    for w in words:
        for label, keys in TARGET_WORDS.items():
            if w in keys:
                return label
    return None


def anchor(question: str) -> str | None:
    low = question.lower()
    hits = [n for n in graph.LABEL_OF if n.lower() in low]
    return max(hits, key=len) if hits else None


def text_retrieval(question: str, k: int = 3) -> dict:
    q = _tokens(question)
    n = len(graph.DOCS)
    scored = []
    for d in graph.DOCS:
        dt = set(_tokens(d["text"]))
        s = sum(math.log(1 + n / _DF[t]) for t in set(q) if t in dt)
        scored.append((round(s, 3), d))
    scored.sort(key=lambda x: -x[0])
    top = [{"id": d["id"], "text": d["text"], "score": s} for s, d in scored[:k] if s > 0]
    label = target_label(question)
    found = sorted({name for t in top for name in graph.LABEL_OF
                    if graph.LABEL_OF[name] == label and name.lower() in t["text"].lower()})
    return {"chunks": top, "values": found, "target": label}


_PLANS = {
    ("Supplier", "Component"): "(s:Supplier {{name:'{a}'}})-[:SUPPLIES]->(x:Component)",
    ("Supplier", "Region"): "(s:Supplier {{name:'{a}'}})-[:LOCATED_IN]->(x:Region)",
    ("Supplier", "Product"): "(s:Supplier {{name:'{a}'}})-[:SUPPLIES]->(:Component)-[:PART_OF]->(x:Product)",
    ("Supplier", "Customer"): "(s:Supplier {{name:'{a}'}})-[:SUPPLIES]->(:Component)-[:PART_OF]->(:Product)-[:SOLD_TO]->(x:Customer)",
    ("Component", "Supplier"): "(c:Component {{name:'{a}'}})<-[:SUPPLIES]-(x:Supplier)",
    ("Component", "Product"): "(c:Component {{name:'{a}'}})-[:PART_OF]->(x:Product)",
    ("Component", "Customer"): "(c:Component {{name:'{a}'}})-[:PART_OF]->(:Product)-[:SOLD_TO]->(x:Customer)",
    ("Component", "Region"): "(c:Component {{name:'{a}'}})<-[:SUPPLIES]-(:Supplier)-[:LOCATED_IN]->(x:Region)",
    ("Product", "Component"): "(p:Product {{name:'{a}'}})<-[:PART_OF]-(x:Component)",
    ("Product", "Customer"): "(p:Product {{name:'{a}'}})-[:SOLD_TO]->(x:Customer)",
    ("Product", "Supplier"): "(p:Product {{name:'{a}'}})<-[:PART_OF]-(:Component)<-[:SUPPLIES]-(x:Supplier)",
    ("Product", "Region"): "(p:Product {{name:'{a}'}})<-[:PART_OF]-(:Component)<-[:SUPPLIES]-(:Supplier)-[:LOCATED_IN]->(x:Region)",
    ("Customer", "Product"): "(u:Customer {{name:'{a}'}})<-[:SOLD_TO]-(x:Product)",
    ("Customer", "Component"): "(u:Customer {{name:'{a}'}})<-[:SOLD_TO]-(:Product)<-[:PART_OF]-(x:Component)",
    ("Customer", "Supplier"): "(u:Customer {{name:'{a}'}})<-[:SOLD_TO]-(:Product)<-[:PART_OF]-(:Component)<-[:SUPPLIES]-(x:Supplier)",
    ("Region", "Supplier"): "(r:Region {{name:'{a}'}})<-[:LOCATED_IN]-(x:Supplier)",
    ("Region", "Component"): "(r:Region {{name:'{a}'}})<-[:LOCATED_IN]-(:Supplier)-[:SUPPLIES]->(x:Component)",
    ("Region", "Product"): "(r:Region {{name:'{a}'}})<-[:LOCATED_IN]-(:Supplier)-[:SUPPLIES]->(:Component)-[:PART_OF]->(x:Product)",
}


def rule_plan(question: str) -> str | None:
    a, t = anchor(question), target_label(question)
    if not a or not t:
        return None
    tpl = _PLANS.get((graph.LABEL_OF[a], t))
    return f"MATCH {tpl.format(a=a.replace(chr(39), ''))} RETURN DISTINCT x.name" if tpl else None


SCHEMA_TEXT = ("Graph schema: (:Supplier)-[:SUPPLIES]->(:Component)-[:PART_OF]->(:Product)-[:SOLD_TO]->(:Customer); "
               "(:Supplier)-[:LOCATED_IN]->(:Region). Every node has a name property.")
CYPHER_SYSTEM = ("You translate a question into ONE read-only Cypher query. " + SCHEMA_TEXT +
                 " Use one MATCH path, put the named entity in {name:'...'}, and end with RETURN DISTINCT x.name where x is the answer node. "
                 "Reply with the query only.\nExample: Which components does Vesta Castings supply?\n"
                 "MATCH (s:Supplier {name:'Vesta Castings'})-[:SUPPLIES]->(x:Component) RETURN DISTINCT x.name")
ANSWER_SYSTEM = "Answer in one or two sentences using only the facts given. Name every answer item. Do not add anything else."


def _extract_query(text: str) -> str:
    m = re.search(r"MATCH\b.*?RETURN\s+(?:DISTINCT\s+)?\w+\.name", text, re.I | re.S)
    return re.sub(r"\s+", " ", m.group(0)) if m else text.strip()


def path_text(p: dict) -> str:
    out = p["nodes"][0]
    for h, n in zip(p["hops"], p["nodes"][1:], strict=True):
        out += f" -[:{h['type']}]-> {n}" if h["forward"] else f" <-[:{h['type']}]- {n}"
    return out


def template_answer(question: str, res: dict) -> str:
    if not res["values"]:
        return "The graph has no path that answers this."
    return f"{', '.join(res['values'])} ({len(res['paths'])} supporting path{'s' if len(res['paths']) != 1 else ''})."


def grounding(answer: str, res: dict) -> list[dict]:
    low = answer.lower()
    on_path = {n for p in res["paths"] for n in p["nodes"]}
    named = [n for n in graph.LABEL_OF if n.lower() in low]
    stray = [n for n in named if n not in on_path]
    missing = [v for v in res["values"] if v.lower() not in low]
    return [{"rule": "every entity named is on a returned path", "ok": not stray, "detail": ", ".join(stray) or "none off-path"},
            {"rule": "every answer item is named", "ok": not missing, "detail": ", ".join(missing) or "all named"}]


def graph_answer(question: str, use_model: bool, query: str | None = None, visitor: str = "") -> dict:
    notes, tier, label, attempts = [], "-", "rule planner", []
    if query is not None:
        source, res = "person", cypher.run(query)
        attempts.append({"by": "person", "query": query, "checks": res["checks"], "ok": res["ok"]})
    else:
        source, res = "rules", None
        if use_model and llm.available():
            prompt, feedback = question, ""
            for _ in range(2):
                reply = llm.chat(CYPHER_SYSTEM, prompt + feedback, max_tokens=90, visitor=visitor)
                if reply is None:
                    notes.append("The model gateway did not answer, so the rule planner wrote the query.")
                    break
                q = _extract_query(reply["text"])
                r = cypher.run(q)
                attempts.append({"by": "model", "query": q, "checks": r["checks"], "ok": r["ok"]})
                tier, label = reply["tier"], reply["label"]
                if r["ok"]:
                    source, res, query = "model", r, q
                    break
                feedback = "\nYour last query was rejected: " + "; ".join(c["detail"] for c in r["checks"] if not c["ok"]) + ". Fix it."
            if res is None and attempts and notes == []:
                notes.append("Both model queries were rejected by the validator, so the rule planner wrote the query.")
        elif use_model:
            notes.append("No model gateway is configured, so the rule planner wrote the query.")
        if res is None:
            query = rule_plan(question)
            if query is None:
                return {"source": "rules", "tier": tier, "label": label, "query": "", "attempts": attempts, "ok": False,
                        "values": [], "paths": [], "answer": "No plan: name one supplier, component, product, customer or region, and what you want back.",
                        "answer_by": "rules", "answer_checks": [], "notes": notes}
            res = cypher.run(query)
            attempts.append({"by": "rules", "query": query, "checks": res["checks"], "ok": res["ok"]})
            if source != "rules":
                tier, label = "-", "rule planner"
    answer, answer_by, answer_checks = template_answer(question, res), "template", []
    if res["ok"] and res["values"] and use_model and query is not None and llm.available():
        facts = "\n".join(path_text(p) for p in res["paths"][:12])
        reply = llm.chat(ANSWER_SYSTEM, f"Question: {question}\nFacts (graph paths):\n{facts}\nAnswer items: {', '.join(res['values'])}",
                         max_tokens=90, visitor=visitor)
        if reply is not None:
            answer_checks = grounding(reply["text"], res)
            if all(c["ok"] for c in answer_checks):
                answer, answer_by = reply["text"].strip(), "model"
                tier, label = reply["tier"], reply["label"]
            else:
                notes.append("The model's wording named something off the paths or left an item out, so the checked template answer is shown.")
    return {"source": source, "tier": tier, "label": label, "query": query, "attempts": attempts, "ok": res["ok"],
            "values": res["values"], "paths": [{**p, "text": path_text(p)} for p in res["paths"]], "checks": res["checks"],
            "answer": answer if res["ok"] else "Query refused; nothing was run.", "answer_by": answer_by,
            "answer_checks": answer_checks, "notes": notes}


def ask(question: str, use_model: bool, visitor: str = "") -> dict:
    question = question.strip()[:300]
    return {"question": question, "text": text_retrieval(question), "graph": graph_answer(question, use_model, visitor=visitor)}
