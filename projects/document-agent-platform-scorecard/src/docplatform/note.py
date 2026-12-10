"""Incident note. A model may word it; its text is kept only if it invents no number and cites real evidence."""
import re

from . import gateway

NUM = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def template(d: dict) -> str:
    lines = [f"{d['title']}."] + [f"{e['text']} [{e['id']}]." for e in d["evidence"]]
    lines.append(f"Proposed: {d['fix']['label']}. Waiting for approval." if d["fix"] else "No change proposed.")
    return " ".join(lines)


def check(text: str, d: dict) -> str | None:
    cited = set(re.findall(r"\bE(\d+)\b", text))
    if not cited:
        return "it cited no evidence"
    unknown = cited - {e["id"][1:] for e in d["evidence"]}
    if unknown:
        return "it cited evidence that does not exist"
    allowed = set(NUM.findall(" ".join([d["title"], d["fix"]["label"] if d["fix"] else ""] + [e["text"] for e in d["evidence"]])))
    stray = [n for n in NUM.findall(re.sub(r"\bE\d+\b", "", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the evidence ({stray[0]})"
    return None


def write(d: dict, use_model: bool, visitor: str = "") -> dict:
    base = {"text": template(d), "source": "written by code from the evidence"}
    if not use_model:
        return base
    prompt = "\n".join([f"Finding: {d['title']}"] + [f"{e['id']}: {e['text']}" for e in d["evidence"]]
                       + [f"Proposed fix: {d['fix']['label']}" if d["fix"] else "No fix needed."])
    try:
        text, tier, label = gateway.chat(
            "Write a three sentence incident note for an on-call engineer. Use only these facts. Copy numbers exactly. "
            "Put the evidence id in brackets after each fact, like [E1].", prompt, visitor, max_tokens=160)
    except gateway.GatewayError as e:
        return base | {"source": f"written by code; no model answered ({e})"}
    reason = check(text, d)
    if reason:
        return base | {"source": f"written by code; the model's note was rejected because {reason}", "rejected": text}
    return {"text": text.strip(), "source": f"worded by a model ({label or tier} tier), numbers checked by code"}
