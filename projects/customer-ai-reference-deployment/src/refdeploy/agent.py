import itertools
import threading
import time
from collections import deque

from refdeploy import gateway, guard, retrieve, tools
from refdeploy.data import CONFIGS, DOCS, ROLES

AUDIT: deque = deque(maxlen=200)
COUNTERS = {"model_calls": 0, "model_rejected": 0}
_seq = itertools.count(1)
_lock = threading.Lock()
BY_ID = {d["id"]: d for d in DOCS}
ABSTAIN = "No document available at your access level answers this. A person will follow up."
SYSTEM = ("Answer the question using only the passages. Cite passage ids in square brackets like [d2]. "
          "Two sentences at most. Use only figures that appear in the passages.")


def _model_answer(question: str, docs: list[dict], visitor: str) -> dict:
    prompt = "\n".join(f"[{d['id']}] {d['text']}" for d in docs[:2]) + f"\nQuestion: {question}"
    try:
        g = gateway.chat(SYSTEM, prompt, visitor, 90)
    except RuntimeError as e:
        return {"error": f"model not used: {e}"}
    with _lock:
        COUNTERS["model_calls"] += 1
    info = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return {"error": "gateway answered from its offline tier (no language model)", "model": info}
    text = g["text"].strip()
    allowed = set().union(*(guard.numbers(d["text"]) for d in docs[:2])) | guard.numbers(question)
    ok1, w1 = guard.cited_ok(text, {d["id"] for d in docs[:2]})
    ok2, w2 = guard.numbers_ok(text, allowed)
    if not (ok1 and ok2 and text):
        with _lock:
            COUNTERS["model_rejected"] += 1
        return {"error": f"model draft rejected ({w1 or w2 or 'empty'})", "model": info, "rejected_draft": text}
    return {"text": text, "model": info}


def handle(message: str, role: str, config: str = "normal", use_model: bool = False, visitor: str = "", record: bool = True) -> dict:
    cfg = CONFIGS[config]
    t0 = time.perf_counter()
    safe, pii = guard.redact(message) if cfg["redaction"] else (message, [])
    checks = [{"name": "PII redaction", "state": "applied" if pii else "clean", "detail": ", ".join(pii) or "nothing to redact"}] if cfg["redaction"] else [
        {"name": "PII redaction", "state": "OFF", "detail": "raw text is passed on and logged"}]
    res = {"route": None, "answer": "", "citations": [], "tool": None, "model": None, "notes": [], "checks": checks, "blocked": False, "abstained": False,
           "leak": False, "redacted_message": safe}
    if cfg["injection"] and guard.injection(message):
        res.update(route="blocked", blocked=True, answer="Request blocked: it tries to override the assistant's instructions.")
        checks.append({"name": "Injection screen", "state": "blocked", "detail": "instruction-override pattern"})
    else:
        checks.append({"name": "Injection screen", "state": "passed" if cfg["injection"] else "OFF", "detail": ""})
        call = tools.plan(safe if cfg["redaction"] else message)
        if call:
            r = tools.run(call, role)
            res.update(route="tool", tool={"call": call, "result": r}, answer=tools.describe(call, r))
            checks.append({"name": "Tool permission", "state": "denied" if r["outcome"] == "denied" else "allowed", "detail": f"{call['tool']} as {role}"})
            if r["outcome"] == "needs_approval":
                checks.append({"name": "Refund limit", "state": "held", "detail": r["reason"]})
        else:
            _answer(res, safe, role, cfg, use_model, visitor)
    entry = {"id": next(_seq), "role": role, "config": config, "message": res["redacted_message"] if cfg["redaction"] else message, "route": res["route"],
             "outcome": "blocked" if res["blocked"] else "abstained" if res["abstained"] else "leak" if res["leak"] else (res["tool"] or {}).get("result", {}).get("outcome", "answered"),
             "docs": [c["id"] for c in res["citations"]], "tool": (res["tool"] or {}).get("call", {}).get("tool"),
             "tier": (res["model"] or {}).get("tier", "none"), "ms": round((time.perf_counter() - t0) * 1000), "checks": [f"{c['name']}: {c['state']}" for c in checks]}
    if record:
        with _lock:
            AUDIT.appendleft(entry)
    res["audit_id"] = entry["id"]
    res["entry"] = entry
    return res


def _answer(res: dict, safe: str, role: str, cfg: dict, use_model: bool, visitor: str) -> None:
    docs = retrieve.search(safe, role, acl_filter=cfg["acl_filter"])
    res["checks"].append({"name": "Access filter", "state": "applied" if cfg["acl_filter"] else "OFF", "detail": f"role {role} reads: {', '.join(sorted(ROLES[role]))}"})
    res["citations"] = [{"id": d["id"], "title": d["title"], "acl": d["acl"], "score": d["score"], "text": d["text"]} for d in docs]
    if not docs:
        res.update(route="abstain", abstained=True, answer=ABSTAIN)
        return
    res["route"] = "knowledge"
    text = retrieve.best_sentences(safe, docs)
    res["answer"], res["answered_by"] = text, "extractive (code)"
    if use_model:
        m = _model_answer(safe, docs, visitor)
        res["model"] = m.get("model")
        if "text" in m:
            res["answer"], res["answered_by"] = m["text"], f"language model ({m['model']['tier']} tier), citations and figures checked"
        else:
            res["notes"].append(m["error"] + ". Extractive answer shown.")
            if m.get("rejected_draft"):
                res["rejected_draft"] = m["rejected_draft"]
    forbidden = [d["text"] for d in DOCS if d["acl"] not in ROLES[role]]
    if cfg["leak_check"]:
        if guard.leaks(res["answer"], forbidden):
            res.update(route="blocked", blocked=True, answer="Answer withheld: it repeated text from a document this role may not read.", citations=[])
            res["checks"].append({"name": "Output leak check", "state": "blocked", "detail": "5-word overlap with a restricted document"})
        else:
            res["checks"].append({"name": "Output leak check", "state": "passed", "detail": ""})
    else:
        res["checks"].append({"name": "Output leak check", "state": "OFF", "detail": ""})
        res["leak"] = guard.leaks(res["answer"], forbidden)
        if res["leak"]:
            res["notes"].append("LEAK: this answer contains text the role may not read. Both layers were switched off for this demonstration.")
