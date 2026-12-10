"""The model reads the evidence rows, names a cause and explains it. Code checks the answer:
the cause must be one of the known labels and every cited id must exist."""
import re

from . import gateway

CAUSES = {"tool_failure": "calls to a tool return errors or timeouts",
          "agent_loop": "one agent repeats the same tool call many times and cost rises, while few calls error",
          "model_slowdown": "model calls take much longer, with no errors",
          "unknown": "the evidence does not settle it"}

# Two labelled lines, not JSON: the small fallback model often breaks JSON.
SYSTEM = ("You are an on-call assistant reading traces of AI agents. Reply with exactly two lines and nothing else.\n"
          "CAUSE: <one label>\n"
          "WHY: <two short plain sentences that cite evidence ids like [e1]>")


def prompt_for(diagnosis: dict) -> str:
    labels = "; ".join(f"{k} = {v}" for k, v in CAUSES.items())
    lines = "\n".join(f"{e['id']}: {e['text']}" for e in diagnosis["evidence"])
    alerts = "\n".join(a["text"] for a in diagnosis["alerts"])
    return f"Labels: {labels}\nAlerts:\n{alerts}\nEvidence:\n{lines}"


def check(text: str, evidence: list) -> dict:
    cause = re.search(r"CAUSE:\W*([a-z_]+)", text)
    why = re.search(r"WHY:[ \t]*(.+?)(?=\n\s*(?:CAUSE:|WHY:)|\n\s*\n|\Z)", text, re.S)
    if not cause or not why:
        raise ValueError("not in the asked format")
    if cause.group(1) not in CAUSES:
        raise ValueError("unknown cause label")
    explanation = " ".join(why.group(1).split())[:600]
    cited = set(re.findall(r"\be\d+\b", explanation))
    if not cited or cited - {e["id"] for e in evidence}:
        raise ValueError("cited evidence that does not exist" if cited else "cited no evidence")
    return {"cause": cause.group(1), "evidence": sorted(cited), "explanation": explanation}


def ask(diagnosis: dict, visitor: str) -> dict:
    try:
        text, tier, label = gateway.chat(SYSTEM, prompt_for(diagnosis), visitor=visitor, max_tokens=220)
        return {"used": True, "tier": tier, "label": label, **check(text, diagnosis["evidence"])}
    except gateway.GatewayError as e:
        return {"used": False, "note": f"No model answer: {e}. The rules' diagnosis is shown."}
    except (ValueError, TypeError, AttributeError) as e:
        return {"used": False, "note": f"The model's answer was rejected ({e}). The rules' diagnosis is shown."}
