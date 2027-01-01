"""A lead agent and two specialists. Their answers were recorded once from a Claude model;
each is stored under the hash of the exact prompt, so a changed prompt finds no answer."""

import hashlib
import json
from functools import lru_cache
from importlib import resources

from .server import SUBJECTS


def _text(path: str) -> str:
    return resources.files("refundcheck").joinpath(path).read_text()


def prompt(role: str, **values) -> str:
    text = _text(f"prompts/{role}.txt")
    for name, value in values.items():
        if not isinstance(value, str):
            value = json.dumps(value, indent=1, ensure_ascii=False)
        text = text.replace("{{" + name + "}}", value)
    return text


def lead_prompt(question: str) -> str:
    return prompt("lead", subjects=", ".join(SUBJECTS), question=question)


def finder_prompt(question: str, order: dict, found: dict) -> str:
    return prompt("finder", question=question, order=order, clauses=found)


def filler_prompt(question: str, order: dict, approved: dict) -> str:
    return prompt("filler", question=question, order=order, approved=approved)


def key(text: str, run: int) -> str:
    return f"{hashlib.sha256(text.encode()).hexdigest()[:20]}:{run}"


@lru_cache(maxsize=1)
def recordings() -> dict[str, dict]:
    try:
        return json.loads(_text("data/recorded.json"))
    except FileNotFoundError:
        return {}


def lookup(text: str, run: int) -> dict | None:
    return recordings().get(key(text, run))
