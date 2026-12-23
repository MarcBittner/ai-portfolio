"""Outreach drafts. A model may write them; code decides whether they can be shown."""
import json
import os
import re
import urllib.request

ASK = {
    "sponsor": "Who now owns this rollout on your side? I would like 30 minutes with them.",
    "renewal": "Can we meet before the renewal to agree what has to be true for it to be worth keeping?",
    "risk": "Could we spend 20 minutes on what is getting in the way for your teams?",
    "expansion": "Would it help to plan the next group of users together?",
    "adoption": "There is a short open session next week for your teams. Shall I send the link?",
}
BANNED = re.compile(r"\b(discount|guarantee\w*|free|refund|credit|promise\w*)\b", re.IGNORECASE)


def template(account: dict, result: dict) -> str:
    lines = [f"Hello {account['name']} team,", ""]
    lines += [f"- {s['say']}." for s in result["signals"] if s["say"]] or ["I wanted to check in on how the rollout is going."]
    lines += ["", ASK.get(result["motion"], ASK["adoption"])]
    return "\n".join(lines)


def problems(text: str, account: dict, result: dict) -> list[str]:
    allowed = set(re.findall(r"\d+", " ".join([s["say"] or "" for s in result["signals"]] + list(ASK.values()))))
    found = []
    if account["name"] not in text:
        found.append("does not name the account")
    if BANNED.search(text):
        found.append("offers money or a promise")
    extra = sorted(set(re.findall(r"\d+", text)) - allowed)
    if extra:
        found.append("states numbers that are not in the account record: " + ", ".join(extra))
    return found


def _model(account: dict, result: dict) -> str:
    prompt = (f"Write a short, plain outreach note to the {account['name']} team. Use only these facts: "
              f"{[s['say'] for s in result['signals'] if s['say']]}. End with: {ASK.get(result['motion'], ASK['adoption'])}")
    body = {"model": os.environ.get("LLM_MODEL", "default"), "messages": [{"role": "user", "content": prompt}]}
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('LLM_API_KEY', '')}"})
    with urllib.request.urlopen(request, timeout=15) as reply:
        return json.load(reply)["choices"][0]["message"]["content"].strip()


def draft(account: dict, result: dict, model=None) -> dict:
    if model is None and os.environ.get("LLM_GATEWAY_URL"):
        model = _model
    if model:
        try:
            text = model(account, result)
        except (OSError, KeyError, ValueError, IndexError) as error:
            note = f"the model did not answer ({type(error).__name__})"
        else:
            failed = problems(text, account, result)
            if not failed:
                return {"text": text, "writer": "model", "note": "Checked against the account record."}
            note = "the model's draft " + "; ".join(failed)
        return {"text": template(account, result), "writer": "template", "note": f"Template used: {note}."}
    return {"text": template(account, result), "writer": "template",
            "note": "Written by the standard template. No model is connected."}
