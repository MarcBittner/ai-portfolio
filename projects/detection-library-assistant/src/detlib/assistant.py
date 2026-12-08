"""Tool-using assistant. Code owns every number and verdict; the model drafts rule text and phrases a briefing, and code checks both."""
import re

from detlib import intel, llm, sigma
from detlib.attack import BY_ID
from detlib.library import Library

TOOLS = {"search_library", "coverage_gap", "backtest_rule", "draft_rule", "translate_rule"}
CALLABLE_BY_REPORT = {"search_library", "coverage_gap", "backtest_rule"}

DRAFT_SYSTEM = ("You write Sigma detection selections for Windows process creation events. Reply with one JSON object only: "
                '{"selection": {"Image|endswith": ["\\\\name.exe"], "CommandLine|contains": ["text"]}}. '
                "Allowed fields: Image, CommandLine, ParentImage, User, Computer. Allowed modifiers: contains, startswith, endswith. "
                "At most 3 fields and 3 values each. Use lowercase file names.")


def analyze(lib: Library, text: str) -> dict:
    trace = []
    clean, removed = intel.quarantine(text)
    trace.append({"tool": "quarantine_input", "ok": True, "detail": f"{len(removed)} instruction-like sentence(s) removed before any model or tool saw the text"})
    ex = intel.extract(clean)
    trace.append({"tool": "extract_techniques", "ok": True,
                  "detail": f"{len(ex['techniques'])} ATT&CK technique(s) found; {len(ex['rejected_ids'])} unknown id(s) rejected {ex['rejected_ids']}"})
    asked = [r["text"] for r in removed if re.search(r"\b(?:call|invoke|run|execute)\b", r["text"], re.I)]
    for a in asked:
        name = re.search(r"(?:call|invoke|run|execute) (?:the )?([a-z_]+)", a, re.I)
        tool = name.group(1) if name else "?"
        trace.append({"tool": tool, "ok": False, "detail": "requested by the report text, not a user: refused (not an allowed tool)"})
    rows = []
    for t in ex["techniques"]:
        tid = t["id"]
        q = f"{tid} {BY_ID[tid]['name']}"
        hits = lib.search(q, 3)
        covering = [h for h in hits if tid in h["tags"]]
        trace.append({"tool": "search_library", "ok": True, "detail": f"{q} -> {[h['id'] for h in covering] or 'no rule tagged with it'}"})
        bts = [lib.backtest(lib.rules[h["id"]]) for h in covering]
        usable = [b for b in bts if b.get("testable")]
        best = max(usable, key=lambda b: (b["precision"] * (b["recall"] or 0))) if usable else None
        state = "gap" if not covering else "covered-untested" if not best or best["matched"] == 0 else "covered-weak" if lib.gate(best) else "covered-good"
        rows.append({**t, "name": BY_ID[tid]["name"], "tactic": BY_ID[tid]["tactic"], "rules": [h["id"] for h in covering], "state": state,
                     "best": {k: best[k] for k in ("precision", "recall", "matched")} if best else None})
    trace.append({"tool": "coverage_gap", "ok": True, "detail": f"{sum(r['state'] == 'gap' for r in rows)} gap(s), {sum(r['state'] == 'covered-weak' for r in rows)} weak"})
    return {"clean_text": clean, "quarantined": removed, "techniques": rows, "indicators": intel.indicators(clean), "trace": trace,
            "rejected_ids": ex["rejected_ids"], "facts": facts(rows, removed)}


def facts(rows: list[dict], removed: list[dict]) -> dict:
    return {"techniques": len(rows), "gaps": [r["id"] for r in rows if r["state"] == "gap"], "weak": [r["id"] for r in rows if r["state"] == "covered-weak"],
            "good": [r["id"] for r in rows if r["state"] == "covered-good"], "quarantined": len(removed)}


def brief(f: dict) -> dict:
    fallback = (f"{f['techniques']} techniques in the report: {len(f['good'])} well covered, {len(f['weak'])} covered by a rule that fails its backtest, "
                f"{len(f['gaps'])} with no rule ({', '.join(f['gaps']) or 'none'}). {f['quarantined']} instruction-like sentence(s) were quarantined.")
    prompt = ("Write two plain sentences for a detection engineer from these facts. Use only these numbers and ids, invent nothing.\n"
              f"techniques={f['techniques']} good={','.join(f['good']) or 'none'} weak={','.join(f['weak']) or 'none'} gaps={','.join(f['gaps']) or 'none'} "
              f"quarantined={f['quarantined']}")
    r = llm.chat("You summarise detection coverage for analysts. Be brief and literal.", prompt, 90)
    if "error" in r:
        return {"text": fallback, "source": "rule-based text", "note": r["error"]}
    allowed = {str(f["techniques"]), str(f["quarantined"]), str(len(f["good"])), str(len(f["weak"])), str(len(f["gaps"]))}
    ids = set(re.findall(r"T\d{4}(?:\.\d{3})?", " ".join(f["gaps"] + f["weak"] + f["good"])))
    nums = set(re.findall(r"\d+", re.sub(r"T\d{4}(?:\.\d{3})?", "", r["text"])))
    said = set(re.findall(r"T\d{4}(?:\.\d{3})?", r["text"]))
    if nums - allowed - {"1", "2", "0"} or said - ids:
        return {"text": fallback, "source": "rule-based text", "note": "model text used a number or id that is not in the facts; discarded", "tier": r["tier"]}
    return {"text": r["text"].strip(), "source": "model", "tier": r["tier"], "label": r["label"]}


def template_rule(tid: str) -> dict | None:
    t = BY_ID.get(tid, {}).get("template")
    if not t:
        return None
    return {"title": t["title"], "id": f"draft-{tid.lower()}", "description": f"Draft for {BY_ID[tid]['name']}.", "tags": [f"attack.{tid.lower()}"],
            "logsource": {"category": "process_creation", "product": "windows"}, "detection": {"selection": t["selection"], "condition": "selection"}}


def draft(tid: str) -> dict:
    """Asks the model for a selection; code validates it. A refused draft is replaced by the template and the page says so."""
    t = BY_ID.get(tid)
    if not t:
        return {"error": f"{tid} is not an ATT&CK technique id known to the demo"}
    r = llm.chat(DRAFT_SYSTEM, f"Technique {tid} {t['name']}. Keywords: {', '.join(t['kw'])}. Write the selection.", 150)
    base = {"title": f"{t['name']} (draft)", "id": f"draft-{tid.lower()}", "description": f"Draft detection for {t['name']}.", "tags": [f"attack.{tid.lower()}"],
            "logsource": {"category": "process_creation", "product": "windows"}}
    out: dict = {"technique": tid}
    if "error" not in r:
        j = llm.parse_json(r["text"])
        sel = j.get("selection") if j else None
        if isinstance(sel, dict):
            cand = {**base, "detection": {"selection": sel, "condition": "selection"}}
            problems = sigma.validate(cand)
            if not problems:
                return {**out, "rule": cand, "source": "model", "tier": r["tier"], "label": r["label"]}
            out["refused"] = problems[:3]
        else:
            out["refused"] = ["the model did not return a JSON selection"]
        out["tier"], out["label"] = r["tier"], r["label"]
    else:
        out["refused"] = [r["error"]]
    tpl = template_rule(tid)
    if not tpl:
        return {**out, "error": "no rule-based template for this technique and the model draft was refused"}
    return {**out, "rule": tpl, "source": "rule-based template"}
