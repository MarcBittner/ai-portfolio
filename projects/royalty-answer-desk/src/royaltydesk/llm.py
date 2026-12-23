"""OpenAI-compatible gateway call, and the checks on what comes back."""
import json
import os
import re
import urllib.request


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "") -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "royalty-answer-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def numbers(text: str) -> set[float]:
    return {round(float(n.replace(",", "")), 2) for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)}


def problem(draft: str, facts: str, must_name: str, required: float | None) -> str:
    """Why a model draft cannot be shown, or an empty string."""
    stray = numbers(draft) - numbers(facts)
    if stray:
        return f"it used a figure the tools did not produce ({', '.join(f'{n:,g}' for n in sorted(stray))})"
    if must_name and must_name.lower() not in draft.lower():
        return "it did not name the artist"
    if required is not None and round(required, 2) not in numbers(draft):
        return "it left out the figure that was asked for"
    return ""
