"""The Monday note to product management and field applications. Code writes the facts; a model may write only the
explanation, and code checks it before anybody reads it."""
import os
import re
from math import floor
from threading import BoundedSemaphore

import httpx

MAX_WORDS = 90
SYSTEM = (
    "You write for a software engineering manager to product managers and field applications engineers. In two or three "
    "short plain sentences explain why the roadmap looks like this. Use only the facts given. Name every stopped item. "
    "Write numbers as digits and only numbers from the facts. No promise, no greeting, no advice. Under 70 words.")
NUMBER_WORDS = (r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand|half|third|"
                r"quarter of|twice|double|triple|percent)\b")
PROMISE = r"\b(guarantee\w*|promis\w+|definitely|certainly|for sure|will (ship|make it|be ready|be done|be delivered))\b"
_slots = BoundedSemaphore(4)


def money(k: float) -> str:
    """Rounded the way the page does it, so that the note and the page never differ by one."""
    return f"${floor(k + 0.5):,}k"


def lines(view: dict) -> list[str]:
    out = []
    for number, week in enumerate(view["freezes"], 1):
        here = [i for i in view["items"] if i["release"] == number and not i["paused"]]
        for status, words in (("on track", "on track"), ("at risk", "at risk"), ("likely to miss", "likely to miss")):
            names = [f"{i['name']} ({floor(i['chance'] * 100 + 0.5)}%)" for i in here if i["status"] == status]
            if names:
                out.append(f"Release {number}, freeze at the end of week {week}, {words}: {', '.join(names)}.")
    stopped = [i["name"] for i in view["items"] if i["paused"]]
    if stopped:
        out.append(f"Stopped this quarter: {', '.join(stopped)}.")
    return out + [f"Changed: {c['text']}." for c in view["changes"]]


def explanation(view: dict) -> str:
    text = (f"The plan now leaves {money(view['loss'])} at risk. Before the changes it was {money(view['base_loss'])}."
            if view["changes"] else f"The plan leaves {money(view['loss'])} at risk.")
    busiest = view["busiest"]
    if busiest:
        items, days = len(busiest["items"]), busiest["waiting"]
        text += (f" Longest queue: {busiest['name']}. {items} {'item waits' if items == 1 else 'items wait'} "
                 f"{days} {'day' if days == 1 else 'days'} in total.")
    stopped = [i["name"] for i in view["items"] if i["paused"]]
    if stopped:
        text += f" We stopped {' and '.join(stopped)} so that other items on this list get those days."
    return text


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problem(text: str, view: dict) -> str:
    """Why this text may not be shown, or an empty string."""
    low = text.lower()
    if not text.strip():
        return "it was empty"
    if len(text.split()) > MAX_WORDS:
        return "it was too long"
    unknown = sorted(_numbers(text) - _numbers("\n".join([*lines(view), explanation(view)])))
    if unknown:
        return f"it used a number that is not in the facts: {unknown[0]}"
    word = re.search(NUMBER_WORDS, low)
    if word:
        return f'it wrote a number as a word: "{word[0]}"'
    promise = re.search(PROMISE, low)
    if promise:
        return f'it made a promise: "{promise[0]}"'
    silent = next((i["name"] for i in view["items"] if i["paused"] and i["name"].lower() not in low), None)
    return f'it did not say that "{silent}" is stopped' if silent else ""


def gateway(system: str, prompt: str) -> str:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions"
    headers = {"authorization": f"Bearer {os.environ['LLM_API_KEY']}"} if os.environ.get("LLM_API_KEY") else {}
    reply = httpx.post(url, headers=headers, timeout=httpx.Timeout(15, connect=4), json={
        "model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 220, "temperature": 0.2,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
    reply.raise_for_status()
    body = reply.json()
    if body.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    return str(body["choices"][0]["message"]["content"]).strip()


def write(view: dict, chat=gateway) -> dict:
    out = {"lines": lines(view), "explanation": explanation(view), "written_by": "rules",
           "why_rules": "No language model is connected."}
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return out
    if not _slots.acquire(blocking=False):
        return out | {"why_rules": "The language model is busy."}
    try:
        text = chat(SYSTEM, "\n".join([*lines(view), explanation(view)]))
    except (httpx.HTTPError, httpx.InvalidURL, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return out | {"why_rules": "The language model did not answer."}
    finally:
        _slots.release()
    bad = problem(text, view)
    if bad:
        return out | {"why_rules": f"The model's text was thrown away: {bad}."}
    return out | {"explanation": text, "written_by": "model", "why_rules": ""}
