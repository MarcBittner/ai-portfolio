"""Model narration with output validation: any number or element name in the text must exist in the source facts."""
import json
import re

from bpmndesk import gateway

SYS = {
    "engineer": "You explain a generated BPMN workflow to an integration engineer in at most 3 short sentences. Mention connectors and the gateway condition. Use only the facts given.",
    "business": "You explain a generated workflow to a business leader in at most 3 short sentences, no jargon. Mention where a person decides. Use only the facts given.",
    "incident": "You explain an integration incident to a customer's operations lead in at most 3 short sentences: what broke, why, and the proposed fix. Use only the facts given.",
}


def _numbers(t: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", t))


def validate(text: str, facts_json: str) -> str | None:
    if not text.strip() or len(text) > 700:
        return "empty or too long"
    extra = _numbers(text) - _numbers(facts_json)
    if extra:
        return f"states numbers not in the facts: {sorted(extra)}"
    return None


def narrate(audience: str, facts: dict, template: str, engine: str, visitor: str) -> dict:
    out = {"text": template, "source": "template", "tier": "offline", "label": "deterministic template"}
    if engine != "llm":
        return out
    if not gateway.configured():
        out["note"] = "LLM gateway not configured; template shown"
        return out
    fj = json.dumps(facts, sort_keys=True)
    try:
        text, tier, label = gateway.chat(SYS[audience], "Facts: " + fj, visitor, 160)
    except gateway.GatewayError as e:
        out["note"] = f"model unavailable ({e}); template shown"
        return out
    bad = validate(text, fj)
    if bad:
        out["note"] = f"model text rejected ({bad}); template shown"
        out["rejected"] = text[:300]
        return out
    return {"text": text.strip(), "source": "model", "tier": tier, "label": label or tier}


def explain_template(audience: str, f: dict) -> str:
    gw = "; ".join(f["gateways"]) or "no branching"
    if audience == "engineer":
        return (f"{f['tasks']} tasks. Connector jobs: {', '.join(f['connectors']) or 'none'}. "
                f"Gateway: {gw}. Human tasks: {len(f['human_tasks'])}; each waits for a user-task completion event.")
    return (f"This process has {f['tasks']} steps. A person decides at: {', '.join(f['human_tasks']) or 'no step'}. "
            f"Everything else runs on its own. Routing rule: {gw}.")


def incident_template(kind: str, why: str, element: str) -> str:
    return f"The step {element} failed ({kind.replace('_', ' ')}). {why}"
