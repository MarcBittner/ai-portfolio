"""A note to the people who rely on the feed. The model may explain; the decision line is written by code."""
import json
import os
import re
import urllib.request

SYSTEM = (
    "You write two or three short, plain sentences to people who rely on an image classifier and are not engineers. "
    "Explain why the decision below was taken, using only the facts given. Do not repeat the decision line. "
    "Do not suggest any other action. Copy numbers exactly as given, in digits, and use no others. No greeting, no headings. "
    "Under 80 words.")

# Words that would tell the reader to do something, and the decision each belongs to.
ACTIONS = {
    "feed": r"correct\w* the (?:feed|camera|picture|image)",
    "mix": r"re-?weight\w*",
    "retrain": r"re-?train\w*",
    "tune": r"fine-?tun\w*",
    "pull": r"tak\w+ (?:the model |it )?(?:off|offline)|switch\w* (?:it |the model )?off|remov\w+ the model",
    "leave": r"leav\w+ (?:it|the model) (?:running|alone|as)|no action",
    "label": r"more labels|another round",
    "other": r"replac\w+ the (?:camera|feed|model)|recalibrat\w+|roll\w* back|shut\w* (?:it |the model |the feed )?down",
}
# "One" is left out: it is mostly a pronoun.
NUMBER_WORDS = (r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|"
                r"seventy|eighty|ninety|hundred|thousand|dozen|half|thirds?|quarters?)\b")
ALLOWED = {"both": {"feed", "mix"}, "pull": {"pull", "label"}}


def facts(site: str, floor: float, result: dict) -> dict:
    d = result["decision"]
    now = result["repairs"][0]
    chosen = next((r for r in result["repairs"] if r["repair"] == d["repair"]), None)
    lines = [f"Feed: {site}", f"Share that must be right: {floor:.0%}",
             f"Right today: {now['right']} of {now['n']} checked pictures"]
    if chosen and chosen is not now:
        lines.append(f"Right with the chosen change: {chosen['right']} of {chosen['n']} of the same pictures")
        lines.append(f"What the change does: {chosen['what']}")
    if d["action"] == "pull":
        lines.append("Every change that was tried failed, was blocked, or could not be proven in time")
    if d["action"] == "label":
        lines.append("No change is proven yet, so people check more pictures first")
    decision = {"ship": f"Decision for {site}: {d['title'].lower()}.",
                "label": f"Decision for {site}: read another round of labels before changing anything.",
                "pull": f"Decision for {site}: take the model off this feed. People read it for now."}[d["action"]]
    return {"decision": decision, "key": d["repair"] or d["action"], "lines": lines, "now": now, "chosen": chosen,
            "action": d["action"], "floor": floor}


def problem(text: str, f: dict) -> str:
    """Why this text may not go out, or nothing."""
    known = set(re.findall(r"\d+(?:\.\d+)?", " ".join(f["lines"])))
    odd = [n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in known]
    odd += re.findall(NUMBER_WORDS, text, re.IGNORECASE)
    if odd:
        return f"it used a number that is not in the record ({odd[0]})"
    mine = ALLOWED.get(f["key"], {f["key"]})
    for action, pattern in ACTIONS.items():
        if action not in mine and re.search(pattern, text, re.IGNORECASE):
            return "it spoke of an action that was not decided"
    if not 5 <= len(text.split()) <= 110:
        return "it was empty or too long"
    return ""


def template(f: dict) -> str:
    now, chosen = f["now"], f["chosen"]
    text = f"We checked {now['n']} pictures by hand. The model as it runs today had {now['right']} right. "
    if f["action"] == "pull":
        return text + f"At least {f['floor']:.0%} must be right, and no change we tried is proven to reach that."
    if f["action"] == "label":
        return text + f"That is not enough to prove that {f['floor']:.0%} are right, with or without a change."
    if chosen is now:
        return text + f"That is enough to prove the required {f['floor']:.0%}, so nothing changes for you."
    return text + (f"With this change it had {chosen['right']} of the same pictures right, which proves the required "
                   f"{f['floor']:.0%}. The next batch is checked by hand again.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 250}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "fielded-model-repair-desk"})
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "30"))) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def write(f: dict, visitor: str = "", chat=None) -> dict:
    out = {"decision": f["decision"], "text": template(f), "source": "template"}
    if chat is None and not os.environ.get("LLM_GATEWAY_URL"):
        return {**out, "reason": "No language model is connected, so this is the fixed text."}
    try:
        text, label = (chat or gateway)(SYSTEM, f["decision"] + "\n" + "\n".join(f["lines"]), visitor)
    except (OSError, RuntimeError, LookupError, TypeError, AttributeError, ValueError):
        return {**out, "reason": "The language model did not answer, so this is the fixed text."}
    wrong = problem(text, f)
    if wrong:
        return {**out, "reason": f"The language model's text was thrown away because {wrong}. This is the fixed text."}
    return {**out, "text": text, "source": label,
            "reason": "Written by a language model. The check found no number outside the record and no other action."}
