"""The note to a site leader. The model words it; code checks it against the diagnosis before anyone sees it."""
import os
import re

import httpx

ASKS = {
    "approve": ("agree which drawings and records the approved tool must cover, and name one person who can decide",
                r"approv"),
    "label": ("sort last month's blocked prompts into open and controlled data with me",
              r"blocked|controlled"),
    "licences": ("confirm who in the group needs a licence first", r"licen[cs]e"),
    "access": ("choose the spot on the floor where a shared screen would be used", r"screen|terminal|access|floor"),
    "workshop": ("release the people who have not passed the check for one session, with a real task of their own",
                 r"workshop|session|training"),
    "job": ("give me two people who do the task every week, so that we can time it together", r"task|time"),
    "replace": ("pause this use while we find out why checking takes so long", r"pause|stop|hold"),
    "manager": ("tell the group which task you expect them to use it for", r"expect"),
    "champion": ("suggest one person whom colleagues already ask for help", r"champion|colleague|person"),
    "listen": ("let me watch five people work for a morning", r"watch|see"),
}
WORDS = {w: str(i) for i, w in enumerate(
    ("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
     "eighteen nineteen").split(), start=2)}
WORDS |= {w: str(10 * i) for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety hundred".split(), start=2)}
VAGUE = re.compile(r"\b(half|third|doubl\w*|tripl\w*|twice|dozens?|hundreds?|majority|most of|quarter of|"
                   r"fifth of|nearly all|almost all|everyone|everybody|nobody|no one)\b")
SYSTEM = (
    "You write a short note from the person who leads AI training to a site leader. Use only the facts given. "
    "Say what is in the way, then make the one request given. Copy figures exactly and add none. Name the group. "
    "Do not promise results, do not blame anyone, do not name any person. At most 110 words, no subject line, "
    "no greeting name, no sign-off.")


def workshop_line(group: dict) -> str:
    if not group["workshop"] or group["workshop"]["verdict"] == "keep":
        return ""
    if any(s["action"] == "workshop" for s in group["steps"]):
        return "Please hold the booked workshop until this is done."
    return "Please hold the booked workshop. Training is not what is missing."


def facts(group: dict) -> dict:
    first = next((x for x in group["links"] if x["key"] == group["first_break"]), None)
    action = group["steps"][0]
    return {
        "group": group["name"],
        "use": f"{group['habit']} of {group['people']} people use the AI tools in most weeks",
        "break": first["evidence"] if first else action["detail"],
        "action": action["title"],
        "ask": ASKS[action["action"]][0],
        "workshop": workshop_line(group),
    }


def template(f: dict) -> str:
    return "\n\n".join(filter(None, [
        f"In {f['group']}, {f['use']}. {f['break']}",
        f"My next step: {f['action'][0].lower()}{f['action'][1:]}. What I need from you: {f['ask']}.",
        f["workshop"]]))


def numbers(text: str) -> set[str]:
    low = text.lower()
    return set(re.findall(r"\d+(?:\.\d+)?", low)) | {WORDS[w] for w in re.findall(r"[a-z]+", low) if w in WORDS}


def problem(text: str, f: dict, action: str) -> str:
    low = " ".join(text.lower().split())
    given = " ".join(f.values())
    extra = numbers(text) - numbers(given)
    if extra:
        return f"it used a figure that is not in the data ({', '.join(sorted(extra))})"
    if VAGUE.search(low):
        return "it described a quantity in vague words"
    if f["group"].lower() not in low:
        return "it did not name the group"
    if not re.search(ASKS[action][1], low):
        return "it did not mention the request"
    if action != "workshop" and re.search(r"\b(workshops?|training sessions?|more training|courses?)\b", low):
        if not (f["workshop"] and re.search(r"\b(hold|cancel|pause|postpone|wait|until|after)\b", low)):
            return "it proposed training where training is not the break"
    if re.search(r"\b(guarantee|will save|will double|promise)\b", low):
        return "it promised a result"
    if len(text.split()) > 170:
        return "it was too long"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    """An OpenAI-compatible chat call without key or model name: the gateway adds both."""
    r = httpx.post(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        json={"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
              "max_tokens": 260},
        headers={"x-visitor-id": visitor}, timeout=httpx.Timeout(20, connect=4))
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("model") or "language model"


def write(group: dict, visitor: str = "", chat=None) -> dict:
    f, action = facts(group), group["steps"][0]["action"]
    if chat is None and os.environ.get("LLM_GATEWAY_URL"):
        chat = gateway
    reason = "No model is connected"
    if chat:
        prompt = "\n".join(f"{k}: {v}" for k, v in f.items() if v)
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            wrong = problem(text, f, action)
            if not wrong:
                return {"text": text, "by": "model", "source": f"Written by {label}",
                        "check": "Checked: every figure is in the data, and the draft mentions the request."}
            reason = f"The model's draft was thrown away: {wrong}"
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
            reason = "The model did not answer"
    return {"text": template(f), "by": "rules", "source": "Written by fixed rules, no model", "check": f"{reason}."}
