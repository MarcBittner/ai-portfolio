"""Claims AI: answers from the written standards only, and code checks the citations."""
import json
import os
import re
import urllib.request

SYSTEM = ("You help a public adjusting claims team. Answer only from the standards given. Cite each standard you use "
          "as [SOP-n]. If they do not answer the question, say so. No other facts. Under 90 words.")
STOP = set(re.findall(r"\w+", "a an and are as at be by do does for from how i in is it of on or our should the to we what when which who "
           "with must go this file claim claims"))


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def search(question: str, standards: list[dict], limit: int = 3) -> list[dict]:
    q = words(question)
    scored = [(len(q & words(s["title"])) * 2 + len(q & words(s["body"])), s) for s in standards]
    return [s for score, s in sorted(scored, key=lambda p: -p[0]) if score > 0][:limit]


def problem(text: str, allowed: set[str]) -> str:
    cited = set(re.findall(r"SOP-\d+", text))
    if not cited:
        return "Model answer cited no standard"
    if cited - allowed:
        return f"Model answer cited {', '.join(sorted(cited - allowed))}, which it was not given"
    return ""


def post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "user-agent": "claim-file-audit-desk",
                                          **headers})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def model(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    if key := os.environ.get("ANTHROPIC_API_KEY"):
        name = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-6")
        d = post("https://api.anthropic.com/v1/messages",
                 {"model": name, "max_tokens": 400, "system": system,
                  "messages": [{"role": "user", "content": prompt}]},
                 {"x-api-key": key, "anthropic-version": "2023-06-01"})
        return "".join(b["text"] for b in d["content"] if b["type"] == "text").strip(), name
    if base := os.environ.get("LLM_GATEWAY_URL"):
        d = post(base.rstrip("/") + "/v1/chat/completions",
                 {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                  "max_tokens": 250}, {"x-visitor-id": visitor})
        if d.get("x_tier") == "offline":
            raise RuntimeError("no model available")
        return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or "language model"
    raise RuntimeError("no model configured")


def answer(question: str, facts: str, standards: list[dict], visitor: str = "", chat=model) -> dict:
    found = search(question, standards)
    if not found:
        return {"text": "No written standard covers that. Ask the Director of Claims to add one.",
                "source": "Search of the standards", "checked": "Nothing matched, so no model was asked", "cited": []}
    library = "\n".join(f"[{s['id']}] {s['title']}: {s['body']}" for s in found)
    prompt = f"Standards:\n{library}\n\nFile facts: {facts or 'none'}\n\nQuestion: {question}"
    try:
        text, label = chat(SYSTEM, prompt, visitor)
        reason = problem(text, {s["id"] for s in found})
        if not reason:
            cited = [s for s in found if re.search(rf"{s['id']}(?!\d)", text)]
            return {"text": text, "source": label, "checked": "Every citation is a standard the model was given",
                    "cited": cited}
    except (OSError, RuntimeError, KeyError, ValueError, TypeError):
        reason = "Model unavailable"
    top = found[0]
    return {"text": f"{top['body']} [{top['id']}]", "source": "Quoted from the standard (no model)",
            "checked": reason, "cited": [top]}
