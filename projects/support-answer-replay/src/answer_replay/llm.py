"""The two small jobs a model may do. Code checks both results and falls back when either is wrong."""
import json
import os
import re
import urllib.request
from collections.abc import Callable

from .answers import BOLD
from .models import AppMap, same_words

Chat = Callable[[str, str], str]
PICK = ("A customer asks a phone company app question. Reply with the id of the one help article that answers it, and "
        "nothing else. Reply NONE if none of them does.")
WORD = ("Rewrite these app instructions in friendly plain English. Reply with a JSON list of strings, one for each step, "
        "in the same order. Keep each control name exactly as it is between double asterisks. Name no other control. "
        "Add no step, price, time or promise. Under 20 words for each step.")


def gateway(system: str, prompt: str) -> str:
    req = urllib.request.Request(
        os.environ["MODEL_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 400}).encode(),
        headers={"content-type": "application/json", "user-agent": "support-answer-replay"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip()


def configured() -> Chat | None:
    return gateway if os.environ.get("MODEL_GATEWAY_URL") else None


def attempt(chat: Chat | None, system: str, prompt: str) -> str | None:
    if chat is None:
        return None
    try:
        return chat(system, prompt)
    except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None


def pick(chat: Chat | None, question: str, five: list[tuple[str, str]]) -> str | None:
    """An id from the list it was given, or nothing."""
    listing = "\n".join(f"{i}: {title}" for i, title in five)
    reply = attempt(chat, PICK, f"Question: {question}\n\nArticles:\n{listing}")
    word = (reply or "").strip().strip(".`\"'")
    return word if word in [i for i, _ in five] else None


def wording_problem(lines: object, controls: list[str], m: AppMap) -> str:
    """Why this wording may not be used. Empty when every control is named once, in order, and no other is."""
    if not isinstance(lines, list) or not all(isinstance(x, str) and 0 < len(x) <= 200 for x in lines):
        return "not a list of short sentences"
    if len(lines) != len(controls):
        return "it changed the number of steps"
    if any("\n" in x for x in lines):
        return "a step has more than one line"
    if [n for x in lines for n in BOLD.findall(x)] != controls:
        return "it dropped, added or reordered a control name"
    others = {c.label for s in m.screens.values() for c in s.controls}
    for x, own in zip(lines, controls, strict=True):
        plain = BOLD.sub(" ", x)
        for label in others:
            if same_words(label) != same_words(own) and re.search(rf"(?<!\w){re.escape(label)}(?!\w)", plain):
                return f"it mentions another control, {label}"
    return ""


def reword(chat: Chat | None, template: list[str], controls: list[str], m: AppMap) -> tuple[list[str], str]:
    """The lines to use and who wrote them."""
    reply = attempt(chat, WORD, json.dumps(template))
    if reply is not None:
        body = re.sub(r"^```(?:json)?\s*|\s*```$", "", reply.strip())
        try:
            lines = json.loads(body)
        except ValueError:
            lines = None
        if not wording_problem(lines, controls, m):
            return lines, "written by a model, checked"
    return template, "written by a template"
