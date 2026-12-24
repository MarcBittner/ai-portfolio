"""The note to the builder. A model may word it; code decides what must be in it and rejects a draft that gets it wrong."""
import os
import re
import threading
import time

import httpx

SYSTEM = ("You write to a colleague who is not a software engineer. They built a work app with an AI assistant. "
          "Say kindly what must change before it can go into production. Go through every numbered item, keep its code (such as SEC-1) "
          "and its file and line exactly as given, and say in plain words why it matters. "
          "Add no other problems, dates, numbers or promises. Do not say the app is approved. Under 220 words. Plain text, no headings.")
PER_MINUTE = 20
_calls: list[float] = []
_lock = threading.Lock()


def facts(app: dict) -> list[dict]:
    items = []
    for c in app["checks"]:
        if c["state"] == "open":
            f = c["findings"][0]
            items.append({"id": c["id"], "title": c["title"], "what": f["message"],
                          "where": f"{f['file']}:{f['line']}" if f["file"] else "", "more": len(c["findings"]) - 1,
                          "who": c["fixer"]})
    return items


def problem(text: str, items: list[dict], name: str) -> str:
    """Why this draft cannot be used, or an empty string."""
    missing = [i["id"] for i in items if i["id"] not in text]
    if missing:
        return f"it left out {', '.join(missing)}"
    known = {i["id"] for i in items}
    extra = sorted(set(re.findall(r"\b[A-Z]{2,4}-\d\b", text)) - known)
    if extra:
        return f"it named {', '.join(extra)}, which is not open"
    lost = [i["where"] for i in items if i["where"] and i["where"] not in text]
    if lost:
        return f"it lost the place {lost[0]}"
    if re.search(r"\b(is|are|been|now|fully) (approved|cleared|production[- ]ready|ready for production)\b|good to go|go ahead and (release|launch)",
                 text, re.IGNORECASE):
        return "it said the app may go out"
    given = set(re.findall(r"\d+", " ".join([name, *(f"{i['id']} {i['title']} {i['what']} {i['where']}" for i in items)])))
    listed = {str(n) for n in range(1, len(items) + 1)}
    invented = sorted(set(re.findall(r"\d+", text)) - given - listed)
    if invented:
        return f"it used the number {invented[0]}, which is not in the findings"
    if len(text.split()) > 320:
        return "it was too long"
    return ""


def template(app: dict, items: list[dict]) -> str:
    out = [f"Thank you for building {app['form']['name']}. Before it can go into production, these points have to be closed:", ""]
    for n, i in enumerate(items, 1):
        place = f" ({i['where']})" if i["where"] else ""
        rest = f" There are {i['more']} more like it." if i["more"] > 1 else " There is 1 more like it." if i["more"] else ""
        you = " This part is yours." if i["who"] == "builder" else ""
        out.append(f"{n}. {i['id']}. Needed: {i['title'][0].lower() + i['title'][1:]}. Found: {i['what']}{place}.{rest}{you}")
    if app["stop"]:
        out += ["", "Please switch the app off today. People can use it again once the points above are closed."]
    return "\n".join(out)


def gateway(prompt: str) -> tuple[str, str]:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    headers = {"authorization": f"Bearer {os.environ['LLM_API_KEY']}"} if os.environ.get("LLM_API_KEY") else {}
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 600}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    answer = httpx.post(f"{base}/v1/chat/completions", json=body, headers=headers, timeout=httpx.Timeout(20, connect=3))
    answer.raise_for_status()
    data = answer.json()
    if data.get("x_tier") == "offline":
        raise ValueError("offline")
    return data["choices"][0]["message"]["content"].strip(), str(data.get("model") or "language model")


def room_left() -> bool:
    now = time.monotonic()
    with _lock:
        _calls[:] = [t for t in _calls if now - t < 60]
        if len(_calls) >= PER_MINUTE:
            return False
        _calls.append(now)
        return True


def write(app: dict, chat=None) -> dict:
    items = facts(app)
    plain = {"text": template(app, items), "by": "rules"}
    if chat is None and not os.environ.get("LLM_GATEWAY_URL"):
        return {**plain, "why": "No model is connected"}
    if chat is None and not room_left():
        return {**plain, "why": "The model is busy with other visitors"}
    lines = [f"{n}. {i['id']} {i['title']}: {i['what']} {i['where']}" for n, i in enumerate(items, 1)]
    prompt = f"App: {app['form']['name']}\nMust change:\n" + "\n".join(lines)
    if app["stop"]:
        prompt += "\nAlso ask them to switch the app off today."
    try:
        text, model = (chat or gateway)(prompt)
    except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        return {**plain, "why": "The model did not answer"}
    if wrong := problem(text, items, app["form"]["name"]):
        return {**plain, "why": f"The model's draft was not used because {wrong}"}
    return {"text": text, "by": "model", "why": f"Written by {model}. Code checked that every open check is named with its place, and that no other check or number was added"}
