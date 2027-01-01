"""Who words the answer: a model behind LLM_GATEWAY_URL, a recorded Claude answer, or the rules."""

import hashlib
import json
import os
import urllib.request
from pathlib import Path

RECORDED = Path(__file__).parent / "recorded.json"
TIMEOUT_SECONDS = 8

INSTRUCTIONS = (
    "You answer one question about a city's zoning code, using only the passage below. "
    'Reply with one JSON object and nothing else: {"answer": "...", "quote": "..."}. '
    '"answer" is one short plain sentence with the number and its unit, with no other remark. '
    '"quote" is the words from the passage that back it, copied exactly. For a table, copy the header line '
    "and the one row you used, with a line break between them. "
    'If the passage does not say, reply {"answer": "This code does not say.", "quote": ""}.'
)


def prompt(city_name: str, units: str, question: str, passage: str, lot_district: str | None) -> str:
    place = f"\nThe lot in the question is in district {lot_district}." if lot_district else ""
    return f"{INSTRUCTIONS}\n\nCity: {city_name}. Lengths in this city are in {units}.\nPassage:\n{passage}\n\nQuestion: {question}{place}"


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def parse(reply: str) -> dict | None:
    start, end = reply.find("{"), reply.rfind("}")
    try:
        data = json.loads(reply[start : end + 1])
    except ValueError:
        return None
    if isinstance(data, dict) and isinstance(data.get("answer"), str) and isinstance(data.get("quote"), str):
        return {"answer": data["answer"][:400], "quote": data["quote"][:800]}
    return None


def recorded(text: str) -> dict | None:
    if not RECORDED.exists():
        return None
    entry = json.loads(RECORDED.read_text()).get(key(text))
    return parse(entry["reply"]) if entry else None


def gateway_configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def ask_gateway(text: str) -> dict | None:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "messages": [{"role": "user", "content": text}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    try:
        request = urllib.request.Request(url, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return parse(json.load(response)["choices"][0]["message"]["content"])
    except Exception:  # noqa: BLE001 - any failure of the other system means the rules answer
        return None
