"""Question to plan to SQL. A model may pick names from the layer; it never writes SQL."""
import json
import os
import pathlib
import re
import urllib.request

import yaml

LAYER = yaml.safe_load((pathlib.Path(__file__).parent / "semantic.yml").read_text())
VIEWS = {"resolved": "gold.customer_360", "raw": "gold.customer_360_raw"}


def refusal(question: str) -> str:
    low = question.lower()
    for rule in LAYER["refused"]:
        if any(re.search(rf"\b{re.escape(w)}", low) for w in rule["words"]):
            return rule["why"]
    return ""


def _hits(low: str, words: list[str]) -> bool:
    return any(re.search(rf"\b{re.escape(w)}", low) for w in words)


def keyword_plan(question: str) -> dict | None:
    low = question.lower()
    segments = [k for k, s in LAYER["segments"].items() if _hits(low, s["words"])]
    low_metric = low.replace("high value", "").replace("high-value", "")
    metric = next((k for k in ("largest_value", "lifetime_value") if _hits(low_metric, LAYER["metrics"][k]["words"])),
                  None)
    if metric is None and (segments or _hits(low, LAYER["metrics"]["customers"]["words"])):
        metric = "customers"
    return {"metric": metric, "segments": segments} if metric else None


def valid_plan(raw: object) -> dict | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("segments", []), list):
        return None
    metric, segments = raw.get("metric"), raw.get("segments", [])
    if metric not in LAYER["metrics"] or any(s not in LAYER["segments"] for s in segments):
        return None
    return {"metric": metric, "segments": list(dict.fromkeys(segments))}


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 80, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "customer-context-layer"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def plan(question: str, visitor: str = "", chat=gateway) -> tuple[dict | None, str]:
    """Return (plan, who planned it). The model's choice is used only if it matches the words the question used."""
    rules = keyword_plan(question)
    note = "Keyword planner (no model)"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        system = ("Pick the metric and segments for the question. Reply with JSON only: "
                  '{"metric": "...", "segments": ["..."]}. Metrics: ' + ", ".join(LAYER["metrics"])
                  + ". Segments: " + ", ".join(f"{k} ({s['definition']})" for k, s in LAYER["segments"].items()))
        try:
            text, label = chat(system, question, visitor)
            found = re.search(r"\{.*\}", text, re.DOTALL)
            chosen = valid_plan(json.loads(found.group(0))) if found else None
            if chosen and rules and set(chosen["segments"]) == set(rules["segments"]):
                return chosen, f"Planned by {label}"
            note = "Keyword planner (model plan did not match the question, so it was not used)"
        except (OSError, RuntimeError, KeyError, ValueError, AttributeError):
            note = "Keyword planner (model unavailable)"
    return rules, note


def compile_sql(chosen: dict, view: str) -> str:
    where = " and ".join(f"({LAYER['segments'][s]['sql']})" for s in chosen["segments"])
    sql = f"select {LAYER['metrics'][chosen['metric']]['sql']} as value\nfrom {VIEWS[view]}"
    return sql + (f"\nwhere {where}" if where else "")


def ask(warehouse, question: str, visitor: str = "", chat=gateway) -> dict:
    why = refusal(question)
    if why:
        return {"refused": why}
    chosen, planner = plan(question, visitor, chat)
    if not chosen:
        return {"refused": "That is not a term in the semantic layer. Try a metric or segment from the glossary."}
    answers = {view: warehouse.rows(compile_sql(chosen, view))[0]["value"] for view in VIEWS}
    return {"metric": LAYER["metrics"][chosen["metric"]]["label"],
            "money": bool(LAYER["metrics"][chosen["metric"]].get("money")),
            "segments": [LAYER["segments"][s]["label"] for s in chosen["segments"]], "plan": chosen,
            "planner": planner, "sql": compile_sql(chosen, "resolved"), **answers}
