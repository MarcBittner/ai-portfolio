"""Asking a model for the facts: the prompt, the recorded answers, and an optional live gateway."""

import json
import os
import time
import urllib.request
from pathlib import Path

from claimtrace.pages import Page

RECORDED = Path(__file__).parent / "data" / "recorded"
SYSTEM = ("You read the pages of one folder of consumer papers and return facts as JSON. "
          "Reply with one JSON object and nothing else.")
ASK = {
    "deposit": """deposit_paid: the security deposit the tenant paid (value like "1850.00")
keys_returned: the day the tenant gave back the keys, not the day the lease ends (value like "2026-09-01")
list_sent: the day the landlord sent the list of deductions, not the inspection day (date)
refunded: the money returned together with that list (amount)
cleaning_repairs: the total deducted for cleaning and repairs (amount)
receipts_attached: "yes" or "no", whether receipts came with the list""",
    "card": """statement_sent: the day the card statement was sent, not the payment due date (value like "2026-06-05")
charge_first: the amount of the first statement line that the dispute letter calls a double charge (like "86.40")
charge_second: the amount of the second such statement line. For both, quote the whole statement line.
notice_received: the day the dispute letter was delivered to the card company, not the day it was written or posted""",
}
FORMAT = """Answer in this form:
{"facts": [{"field": "...", "value": "...", "page": 1, "quote": "..."}]}
"quote" is the words of one line, copied exactly as that page has them, including the value. Never repair a
reading error in a quote. If the line is there but its value cannot be read with certainty, set "value" to null and
quote the line as it is. If no line is about a field, leave the field out."""


def build_prompt(kind: str, pages: list[Page]) -> str:
    body = "\n\n".join(f"=== page {n} ===\n{page.text()}" for n, page in enumerate(pages, 1))
    return f"Facts wanted:\n{ASK[kind]}\n\n{FORMAT}\n\n{body}\n"


def parse_answer(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    try:
        found = json.loads(text[start:end + 1])
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _live(prompt: str) -> dict:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if key := os.environ.get("LLM_GATEWAY_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(f"{base}/v1/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=float(os.environ.get("LLM_TIMEOUT", "20"))) as reply:
        return parse_answer(json.load(reply)["choices"][0]["message"]["content"])


_cache: dict[str, dict] = {}
_failed: dict[str, float] = {}


def answer_for(case_id: str, kind: str, pages: list[Page]) -> tuple[dict, str]:
    """The model's answer and who gave it. A gateway that fails gives way to the recorded answer."""
    if os.environ.get("LLM_GATEWAY_URL") and time.monotonic() - _failed.get(case_id, -1e9) > 300:
        if case_id not in _cache:
            try:
                answer = _live(build_prompt(kind, pages))
                if not answer.get("facts"):
                    raise ValueError("no facts")
                _cache[case_id] = answer
            except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
                _failed[case_id] = time.monotonic()
        if case_id in _cache:
            return _cache[case_id], "a live model through the gateway"
    path = RECORDED / f"{case_id}.json"
    recorded = json.loads(path.read_text()) if path.exists() else {}
    return parse_answer(recorded.get("answer", "")), "recorded answers of a Claude model"
