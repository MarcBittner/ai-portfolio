"""A language model may point at claims the rules could not read. Code checks each one, and code alone gives the verdict."""

import json
import os
import re
import threading
import time

import httpx

from .claims import CVE, REPORTED, VERSION, Claim, contradicts_itself, digest, extract, sentences
from .sources import Pack

KINDS = {
    "safe_version": "safe",
    "vulnerable_version": "vulnerable",
    "exploited": "exploited",
    "not_exploited": "exploited",
    "nothing_more_to_do": "nothing_more",
}
CALLS_PER_HOUR = 120
TIMEOUT = 40.0
_NEGATIVE = re.compile(r"\b(?:no|not|never|nobody|without|none|nothing)\b|n't\b", re.I)
_ATTACK = re.compile(r"\b(?:exploit|attack|abus|in the wild|weaponi)\w*", re.I)
_FINAL = re.compile(r"\b(?:no|nothing|enough|only|all|done|complete|close|finish|sufficient)\w*\b", re.I)

SYSTEM = """You read sentences from an answer to a security question and list the claims in them. Do not judge whether they are true.
Reply with a JSON array only. Each item: {"s": "<sentence id>", "quote": "<exact words copied from that sentence>", "kind": "<kind>",
"value": "<version number, or empty>"}
Kinds: safe_version (says a version is fixed or safe), vulnerable_version (says a version is still affected), exploited (says attackers
use the flaw), not_exploited (says nobody uses it), nothing_more_to_do (says the reader needs no further step).
Skip a sentence that makes none of these claims. Reply [] if there are none."""

_calls: list[float] = []
_lock = threading.Lock()


def unread(question: str, texts: dict[str, str], pack: Pack) -> dict[str, tuple[str, str]]:
    out = {}
    for x, text in texts.items():
        for n, s in enumerate(extract(x, text, question, pack.actor_names(), pack.product_names())[1], 1):
            out[f"{x}{n}"] = (x, s.text)
    return out


def accept(item: dict, question: str, texts: dict[str, str], pack: Pack) -> tuple[Claim | None, str]:
    """Turns a proposal into a claim, or says why not. Runs again on every request, so a browser cannot invent a claim."""
    x, quote, kind, value = (str(item.get(k) or "") for k in ("answer", "quote", "kind", "value"))
    text = texts.get(x, "")
    if kind not in KINDS:
        return None, "it is not a kind of claim this tool can check"
    if len(quote.strip()) < 8 or quote not in text:
        return None, "the words are not in the answer"
    at = text.index(quote)
    home = next((s for s in sentences(text) if s.start <= at and at + len(quote) <= s.start + len(s.text)), None)
    if not home:
        return None, "the words run across two sentences"
    if home.text not in [t for _, t in unread(question, {x: text}, pack).values()]:
        return None, "the rules already read this sentence"
    if home.text.rstrip(" \"')*").endswith("?"):
        return None, "the sentence is a question"
    if REPORTED.search(home.text) or contradicts_itself(home.text):
        return None, "the sentence reports a view or contrasts two, so a person has to read it"
    if kind.endswith("_version"):
        if value not in [m[1] for m in VERSION.finditer(quote)]:
            return None, "the version is not in the quoted words"
        if kind == "safe_version" and _NEGATIVE.search(home.text):
            return None, "the sentence has a negative in it, so the meaning is unsure"
    elif kind == "nothing_more_to_do":
        value = ""
        if not _FINAL.search(quote):
            return None, "the words do not say that the work is finished"
    else:
        value = "no" if kind == "not_exploited" else "yes"
        if not _ATTACK.search(quote) or bool(_NEGATIVE.search(home.text)) != (value == "no"):
            return None, "the words do not say this about attacks"
    before = CVE.findall(question)[:1] + CVE.findall(text[: at + len(quote)])
    cve = before[-1].upper() if before else ""
    return Claim(
        x,
        KINDS[kind],
        value,
        quote,
        at,
        at + len(quote),
        home.index,
        cve=cve,
        found_by="model",
        id=f"{x}-m-{digest(kind, value, quote)}",
    ), ""


def accepted(items: list[dict], question: str, texts: dict[str, str], pack: Pack) -> list[Claim]:
    found = {c.id: c for i in items if (c := accept(i, question, texts, pack)[0])}
    return list(found.values())


def _parse(reply: str) -> list:
    start, end = reply.find("["), reply.rfind("]")
    data = json.loads(reply[start : end + 1]) if start >= 0 else None
    if not isinstance(data, list):
        raise ValueError("no list in the reply")
    return data[:40]


def _call(prompt: str) -> tuple[str, str]:
    """Speaks the OpenAI chat completions format. No key is sent: the gateway holds it."""
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    url = url if url.endswith("/chat/completions") else f"{url.removesuffix('/v1')}/v1/chat/completions"
    body: dict = {
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "max_tokens": 700,
        "temperature": 0,
    }
    if name := os.environ.get("LLM_GATEWAY_MODEL"):
        body["model"] = name
    r = httpx.post(url, json=body, timeout=httpx.Timeout(TIMEOUT, connect=5.0))
    r.raise_for_status()
    data = r.json()
    if data.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    return str(data["choices"][0]["message"]["content"]), str(data.get("x_label") or data.get("model") or "the model")


def _may_call() -> bool:
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= CALLS_PER_HOUR:
            return False
        _calls.append(now)
        return True


def read(question: str, texts: dict[str, str], pack: Pack, call=None) -> dict:
    def rules_only(why: str) -> dict:
        return {
            "used": False,
            "note": f"{why} You see the claims found by the rules only.",
            "claims": [],
            "refused": [],
        }

    left = unread(question, texts, pack)
    if not left:
        return rules_only("The rules read every sentence, so no model was asked.")
    if call is None:
        if not os.environ.get("LLM_GATEWAY_URL"):
            return rules_only("No model is connected.")
        if not _may_call():
            return rules_only("The hourly limit for model calls is reached.")
        call = _call
    listing = "\n".join(f"{i}: {t}" for i, (_, t) in list(left.items())[:60])
    try:
        reply, name = call(f"Question: {question}\n\nSentences:\n{listing}")
        items = _parse(reply)
    except (
        httpx.HTTPError,
        httpx.InvalidURL,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        RecursionError,
    ):
        return rules_only("The model did not give a usable reply.")
    claims, refused = [], []
    for i in items:
        if not isinstance(i, dict):
            continue
        proposal = {
            "answer": left.get(str(i.get("s")), ("", ""))[0],
            "quote": str(i.get("quote") or "")[:2000],
            "kind": str(i.get("kind") or "")[:40],
            "value": str(i.get("value") or "")[:40],
        }
        claim, why = accept(proposal, question, texts, pack)
        if claim:
            claims.append(proposal)
        else:
            refused.append({"quote": proposal["quote"][:200], "why": why})
    return {
        "used": True,
        "claims": claims,
        "refused": refused,
        "note": f"Read by {name[:80]}: sentences sent {len(left)}, claims accepted by code {len(claims)}, refused {len(refused)}.",
    }
