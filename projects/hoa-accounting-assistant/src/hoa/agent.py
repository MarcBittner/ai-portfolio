"""Plan -> tool call -> grounded answer -> draft that a person approves."""
from __future__ import annotations

import json
import re
import time

from . import data, llm
from .search import Index

FEE_CENTS = 2500
TOOLS = {
    "search_documents": "rules and governing documents",
    "owner_account": "balance of one unit",
    "draft_late_fee": "prepare a late fee charge for one unit",
    "draft_payment_plan": "prepare a payment plan for one unit",
}
ACTIONS = {"draft_late_fee", "draft_payment_plan"}


class Store:
    def __init__(self):
        self.index = Index()
        self.clean, self.rejected = data.silver(data.BRONZE)
        self.reset()

    def reset(self):
        self.drafts: list[dict] = []
        self.posted: list[dict] = []
        self.audit: list[dict] = []
        self.metrics = {"requests": 0, "model_answers": 0, "rule_answers": 0,
                        "model_rejected": 0, "latency_ms": []}

    def accounts(self) -> dict:
        return data.gold(self.clean, self.posted)


def rule_plan(q: str) -> dict:
    unit = re.search(r"\b(1\d\d)\b", q)
    low = q.lower()
    if not unit:
        return {"tool": "search_documents", "unit": None}
    if re.search(r"payment plan|instal", low) and re.search(r"draft|set ?up|create|offer", low):
        tool = "draft_payment_plan"
    elif "late fee" in low and re.search(r"draft|charge|apply|add", low):
        tool = "draft_late_fee"
    else:
        tool = "owner_account"
    return {"tool": tool, "unit": unit.group(1)}


def model_plan(q: str, visitor: str) -> dict | None:
    system = ("Pick one tool. Reply with JSON only: {\"tool\": name, \"unit\": string or null}. "
              + "; ".join(f"{k} = {v}" for k, v in TOOLS.items()))
    reply = llm.chat(system, q, visitor, 40)
    if not reply:
        return None
    try:
        plan = json.loads(re.search(r"\{.*?\}", reply["text"], re.DOTALL).group(0))
        tool, unit = plan["tool"], plan.get("unit")
        unit = None if unit in (None, "", "null") else str(unit)
    except (AttributeError, ValueError, KeyError, TypeError):
        return None
    # The model may not choose an action the person did not ask for, or invent a unit.
    expected = rule_plan(q)
    if tool not in TOOLS or unit != expected["unit"]:
        return None
    if tool in ACTIONS and tool != expected["tool"]:
        return None
    return {"tool": tool, "unit": unit}


def grounded(text: str, facts: str, ids: set[str]) -> bool:
    ref = r"\b(?:CCR|RULE|BYL)-\d+\.\d+"
    cited = set(re.findall(ref, text))
    if not cited <= ids or (ids and not cited):
        return False
    body = re.sub(ref, " ", text)

    def numbers(s):
        return {n.replace(",", "").removesuffix(".00").rstrip(".")
                for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}

    return numbers(body) <= numbers(facts)


def _account_facts(a: dict) -> str:
    s = (f"Unit {a['unit']} ({a['owner']}) owes {data.money(a['balance'])} as of {data.AS_OF}: "
         f"charged {data.money(a['charged'])}, posted payments {data.money(a['paid'])}.")
    if a["unposted"]:
        s += (f" The bank feed shows {data.money(a['unposted'])} received but not yet posted "
              f"({', '.join(a['unposted_refs'])}); reconcile before acting.")
    return s


def _draft(store: Store, tool: str, a: dict) -> tuple[str, dict | None]:
    unit = a["unit"]
    if a["unposted"]:
        return "No draft: an unposted bank deposit must be reconciled first.", None
    if a["balance"] <= 0:
        return "No draft: the account has no past due balance.", None
    existing = next((d for d in store.drafts
                     if d["unit"] == unit and d["kind"] == tool and d["status"] != "rejected"), None)
    if existing:
        return f"A draft for this already exists ({existing['id']}, {existing['status']}).", existing
    if len(store.drafts) >= 40:
        return "No draft: the approval queue is full. Reset the demo.", None
    if tool == "draft_late_fee":
        if any(d["unit"] == unit and d["kind"] == "draft_payment_plan" and
               d["status"] == "approved" for d in store.drafts):
            return "No draft: the owner is on an approved payment plan.", None
        summary = f"Late fee of {data.money(FEE_CENTS)} for unit {unit}"
        basis = "CCR-6.2"
    else:
        monthly = -(-a["balance"] // 6)
        summary = (f"Payment plan for unit {unit}: {data.money(a['balance'])} over 6 months, "
                   f"{data.money(monthly)} a month")
        basis = "CCR-6.3"
    d = {"id": f"d{len(store.drafts) + 1}", "kind": tool, "unit": unit, "summary": summary,
         "basis": basis, "lineage": a["lineage"], "status": "waiting for approval"}
    store.drafts.append(d)
    return f"Draft {d['id']} is waiting for approval: {summary}.", d


def ask(store: Store, q: str, *, use_model: bool, hybrid: bool, actions: bool,
        visitor: str = "") -> dict:
    start = time.perf_counter()
    trace = []

    def step(name, detail):
        trace.append({"step": name, "detail": detail,
                      "ms": round((time.perf_counter() - start) * 1000)})

    plan = model_plan(q, visitor) if use_model and rule_plan(q)["unit"] else None
    planner = "model" if plan else "rules"
    plan = plan or rule_plan(q)
    step("plan", f"{plan['tool']} unit={plan['unit']} ({planner})")

    mode = "hybrid" if hybrid else "keyword"
    draft, warnings, account = None, [], None
    unit, tool = plan["unit"], plan["tool"]
    account = store.accounts().get(unit) if unit else None
    if unit and not account:
        facts, sources = f"Unit {unit} is not in the owner register.", []
        step("tool", "unknown unit")
    else:
        query = {"draft_late_fee": "late fee delinquent",
                 "draft_payment_plan": "payment plan instalments",
                 "owner_account": q}.get(tool, q)
        sources = store.index.search(query, mode, 2)
        step("retrieve", f"{mode}: {', '.join(s['id'] for s in sources) or 'nothing'}")
        parts = []
        if account:
            parts.append(_account_facts(account))
            step("tool", f"owner_account({unit}) from {len(account['lineage'])} source rows")
            warnings = [f"{f['source']} is {f['age_days']} days old (limit {f['limit_days']})."
                        for f in data.freshness() if f["stale"]]
        if tool in ACTIONS:
            if actions:
                note, draft = _draft(store, tool, account)
            else:
                note = "Actions are switched off by feature flag; nothing was drafted."
            parts.append(note)
            step("action", note)
        facts = " ".join(parts)

    context = facts + "".join(f"\n[{s['id']}] {s['title']}: {s['text']}" for s in sources)
    template = facts
    if sources:
        template = f"{facts} {sources[0]['text']} [{sources[0]['id']}]".strip()
    if not template:
        template = "I can't find that in the association's documents. Ask the community manager."

    answer, source = template, "rules"
    if use_model and sources and tool not in ACTIONS:
        reply = llm.chat("Answer in at most two sentences using only the facts. Always end with "
                         "the id of the section you used in square brackets, such as [CCR-6.2].",
                         f"Facts:\n{context}\n\nQuestion: {q}", visitor)
        if reply and grounded(reply["text"], context, {s["id"] for s in sources}):
            answer, source = reply["text"], reply["label"]
        elif reply:
            source = "rules (model answer failed the grounding check)"
            store.metrics["model_rejected"] += 1
        else:
            source = "rules (no model answered)"
    step("answer", source)

    m = store.metrics
    m["requests"] += 1
    m["model_answers" if not source.startswith("rules") else "rule_answers"] += 1
    m["latency_ms"] = [*m["latency_ms"], trace[-1]["ms"]][-200:]
    return {"answer": answer, "source": source, "citations": sources, "account": account,
            "draft": draft, "warnings": warnings, "trace": trace}


def decide(store: Store, draft_id: str, approve: bool) -> dict:
    d = next((x for x in store.drafts if x["id"] == draft_id), None)
    if not d:
        raise KeyError(draft_id)
    if d["status"] != "waiting for approval":
        return {**d, "note": "already decided; nothing was posted again"}
    d["status"] = "approved" if approve else "rejected"
    if approve and d["kind"] == "draft_late_fee":
        store.posted.append({"row": f"g-{d['id']}", "source": "approval", "ref": d["id"],
                             "unit": d["unit"], "kind": "charge", "cents": FEE_CENTS,
                             "date": str(data.AS_OF)})
    store.audit.append({"draft": d["id"], "decision": d["status"], "summary": d["summary"]})
    return d
