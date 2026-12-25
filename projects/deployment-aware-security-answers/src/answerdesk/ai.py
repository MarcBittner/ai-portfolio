"""The cover note. A model may write it; code checks it against the letter it goes with."""
import http.client
import json
import os
import re
import urllib.request

from .data import MODELS

AUDIENCES = ("CISO", "Architecture review board", "CIO")
OVERCLAIMS = ("guarantee", "100%", "fully compliant", "fully secure", "zero risk", "fedramp", "hitrust", "certified",
              "unhackable")
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "eleven": 11, "twelve": 12}
WEEKDAY_DATE = r"\b(?:Mon|Tue|Wed|Thu|Fri) \d{1,2} [A-Z][a-z]{2}\b"

SYSTEM = ("You write the short cover note a vendor's architect sends to a customer with security review answers. "
          "Use only the facts given. Name the deployment and every follow-up topic with its date exactly as written. "
          "Give each follow-up as topic, then its date. Name no other deployment. If answers were corrected or withdrawn, say so plainly. "
          "No promises, no certifications, no praise, no extra numbers. Under 110 words, plain text.")


def problem(text: str, facts: dict) -> str:
    low = text.lower()
    if facts["model"].lower() not in low:
        return "it does not name the deployment"
    for info in MODELS.values():
        if info["name"] != facts["model"] and info["name"].lower() in low:
            return f"it names another deployment, {info['name']}"
    for topic, day in facts["follow"]:
        if topic.lower() not in low or day not in text:
            return f"it leaves out {topic} on {day}"
        after = [re.search(WEEKDAY_DATE, text[m.end():]) for m in re.finditer(re.escape(topic), text, re.IGNORECASE)]
        if not any(d and d.group() == day for d in after):
            return f"it gives the wrong date for {topic}"
    if facts["corrected"] and "correct" not in low:
        return "it does not say that answers are corrected"
    if facts["withdrawn"] and not re.search("withdr[ae]w|take back", low):
        return "it does not say that an answer is withdrawn"
    rest = text
    for known in [d for _, d in facts["follow"]] + [t for t, _ in facts["follow"]] + facts["withdrawn"]:
        rest = re.sub(re.escape(known), " ", rest, flags=re.IGNORECASE)
    for word in OVERCLAIMS:
        if word in rest.lower():
            return f"it claims too much: \"{word}\""
    allowed = {facts["answered"], facts["corrected"], len(facts["withdrawn"]), len(facts["follow"])}
    if stray := re.search(WEEKDAY_DATE, rest):
        return f"it gives a date we did not set, {stray.group()}"
    if stray := re.search(r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\btomorrow\b|\bnext week\b", rest.lower()):
        return f"it gives a date we did not set, {stray.group()}"
    for number in re.findall(r"\d+", rest):
        if int(number) not in allowed:
            return f"it uses a number we did not give, {number}"
    for word in re.findall(r"[a-z]+", rest.lower()):
        if word in NUMBER_WORDS and NUMBER_WORDS[word] not in allowed:
            return f"it uses a number we did not give, {word}"
    if len(text.split()) > 150:
        return "it is too long"
    return ""


def template(facts: dict, audience: str) -> str:
    lead = {"CISO": "Here is what changed and what is still open.",
            "Architecture review board": "This is the written basis for your review.",
            "CIO": "Here is where the security review stands."}[audience]
    lines = [f"To the {audience} of {facts['customer']}", "",
             f"{lead} Every answer is written for your deployment: {facts['model']}."]
    if facts["corrected"]:
        lines.append(f"We correct earlier answers. Corrected and attached: {facts['corrected']}.")
    elif facts["answered"]:
        lines.append(f"Answers attached: {facts['answered']}.")
    if facts["withdrawn"]:
        lines.append(f"We withdraw our earlier answer on {', '.join(facts['withdrawn'])}. Please do not rely on it.")
    if facts["follow"]:
        lines += ["", "Still to come:"] + [f"- {topic}: {day}" for topic, day in facts["follow"]]
    return "\n".join(lines)


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 300}).encode(),
        headers={"content-type": "application/json", "user-agent": "deployment-aware-security-answers"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def note(facts: dict, audience: str, chat=gateway) -> dict:
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        reason = "No model is connected."
    else:
        try:
            text, label = chat(SYSTEM, f"Reader: {audience}\nFacts: {json.dumps(facts)}")
            why = problem(text, facts)
            if not why:
                return {"text": text, "source": "model", "label": label,
                        "reason": "Checked by code: it names the deployment and each open answer with its date. "
                                  "It has no number the letter does not have, and no banned claim."}
            reason = f"The model's note was rejected: {why}."
        except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            reason = "The model did not answer."
    return {"text": template(facts, audience), "source": "rules", "label": "standard text", "reason": reason}
