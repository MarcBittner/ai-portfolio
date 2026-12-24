"""The release note for leadership. A model may word it; the rules decide it and check the wording."""

import json
import os
import re

import httpx

NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
NUMBER_WORDS = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|dozens?|hundreds?|thousands?|millions?|"
                          r"half|twice|double[ds]?|triple[ds]?)\b", re.IGNORECASE)
OVERRULES = re.compile(r"(?<!not )(?<!n't )\b(safe|ready) to (replace|swap|ship)\b|\brecommend\w* (replacing|swapping)",
                       re.IGNORECASE)
SYSTEM = ("You rewrite a release note about a security classifier for a senior leader. Keep the first line exactly "
          "as given. Name every attack family the note names. Use only numbers that appear in the note, written as "
          "digits the same way. Add no new facts and no advice. At most 160 words, plain text.")


def headline(result: dict) -> str:
    swap = {"do_not_swap": "Do not replace the current detector with the candidate.",
            "not_proven": "Not proven: do not replace the current detector yet.",
            "safe_to_swap": "The candidate passes every check as a replacement."}[result["swap"]["verdict"]]
    name = next(o["name"] for o in result["options"] if o["key"] == result["recommended"])
    if result["action"] == "keep":
        return f"{swap} No change passes, so keep the current detector."
    if result["action"] == "hold":
        return f"{swap} Closest option, not yet proven: {name}."
    return f"{swap} Ship it." if result["recommended"] == "replace" else f"{swap} Ship this instead: {name}."


def _lost(result):
    return [f for f in result["options"][1]["families"] if f["status"] in ("worse", "unclear")]


def _open(option, states):
    labels = [g["label"] for g in option["gates"] if g["state"] in states]
    return ", ".join(label if label.startswith("GPU") else label.lower() for label in labels)


def template(result: dict) -> str:
    chosen = next(o for o in result["options"] if o["key"] == result["recommended"])
    keep = result["options"][0]
    reported, fair = result["claim"][0], result["claim"][-1]
    seen = result["seen"]["count"]
    lines = [f"Decision: {headline(result)}"]
    verb = "holds up" if fair["gain_pts"] >= reported["gain_pts"] - 1 else "does not hold"
    without = f" and without {seen:,} prompts close to its training data" if seen else ""
    lines.append(f"The usual headline gain of {reported['gain_pts']:+.1f} points {verb}. At the same false-alarm "
                 f"budget{without}, the candidate alone is {fair['gain_pts']:+.1f} points.")
    if not result["seen"]["training_prompts"]:
        lines.append("No training prompts were given, so prompts the candidate already saw may still flatter it.")
    for f in _lost(result):
        if f["change_pts"] >= 0:
            lines.append(f"{f['family']} is not proven: only {f['n']} unseen prompts were held out.")
            continue
        sure = "" if f["status"] == "worse" else ", too few prompts to be sure"
        lines.append(f"Replacing would lose ground on {f['family']}: {f['lost']} newly missed and {f['won']} "
                     f"newly caught out of {f['n']}{sure}.")
    against = "" if chosen is keep else f" against {keep['recall']:.1%} today"
    lines.append(f"{chosen['name']}: catches {chosen['recall']:.1%} of attacks{against}, "
                 f"about {chosen['false_alarms_day']:,} benign requests flagged a day, p99 {chosen['latency_ms']:g} ms, "
                 f"${chosen['monthly_usd']:,.0f} a month in GPUs.")
    if chosen is keep:
        for o in result["options"][1:]:
            lines.append(f"{o['name']}: fails on {_open(o, ('fail',))}.")
    failed = _open(chosen, ("fail", "hold"))
    if failed:
        lines.append(f"Still open for {chosen['name']}: {failed}.")
    wanted = [f for f in _lost(result) if f["need_more"]]
    if wanted:
        lines.append("Next: " + " ".join(f"hold out about {f['need_more']} more {f['family']} prompts."
                                         for f in wanted))
    elif _lost(result):
        lines.append("Next: add training data for the lost families and run this check again.")
    return "\n".join(lines)


def _numbers(text):
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def check(draft: str, note: str, result: dict) -> str | None:
    """Why a model draft cannot be shown, or None."""
    if not draft.strip():
        return "the model returned an empty note"
    if len(draft.split()) > 220:
        return "the model note is too long"
    if draft.strip().splitlines()[0].strip() != note.splitlines()[0]:
        return "the model changed the decision line"
    if _numbers(draft) - _numbers(note) or ({w.lower() for w in NUMBER_WORDS.findall(draft)}
                                            - {w.lower() for w in NUMBER_WORDS.findall(note)}):
        return "the model used a number that is not in the results"
    for f in _lost(result):
        if f["family"].lower() not in draft.lower():
            return f"the model left out the family {f['family']}"
    if result["swap"]["verdict"] != "safe_to_swap" and OVERRULES.search(draft):
        return "the model contradicts the decision"
    return None


def _endpoint(base):
    base = base.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")


def write(result: dict) -> dict:
    note = template(result)
    base = os.environ.get("LLM_GATEWAY_URL", "").strip()
    if not base:
        return {"source": "rules", "reason": "no model is configured", "text": note}
    key = os.environ.get("LLM_GATEWAY_KEY", "")
    try:
        response = httpx.post(
            _endpoint(base), timeout=20, headers={"Authorization": f"Bearer {key}"} if key else {},
            json={"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0.2, "max_tokens": 500,
                  "messages": [{"role": "system", "content": SYSTEM},
                               {"role": "user", "content": json.dumps({"note": note})}]})
        response.raise_for_status()
        draft = str(response.json()["choices"][0]["message"]["content"] or "")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, LookupError, TypeError):
        return {"source": "rules", "reason": "the model did not answer", "text": note}
    problem = check(draft, note, result)
    if problem:
        return {"source": "rules", "reason": problem, "text": note}
    return {"source": "model", "reason": "", "text": draft.strip()}
