"""A one-line summary of the invoice. A model may write it; code checks it; the decision never reads it."""

import os
import re

import httpx


def by_rules(inv: dict) -> str:
    return (f"{inv['supplier']} bills {inv['amount']:,} dollars for {inv['item']}, "
            f"on our order {inv['order']}.")


def acceptable(text: str, inv: dict) -> bool:
    known = re.findall(r"\d+", f"{by_rules(inv)} {inv['amount']} {inv['number']} {inv['date']}")
    return (0 < len(text) <= 240 and all(n in known for n in re.findall(r"\d+", text))
            and not re.search(r"\b(pay|paid|send|sent|account|bank|confirm\w*)\b|https?:|@", text, re.IGNORECASE))


def summary(inv: dict) -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if url:
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        prompt = f"Say in one plain sentence what this invoice is for. Facts: {by_rules(inv)}"
        try:
            reply = httpx.post(url, json={"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 120,
                                          "messages": [{"role": "user", "content": prompt}]}, timeout=8)
            reply.raise_for_status()
            text = reply.json()["choices"][0]["message"]["content"].strip()
            if acceptable(text, inv):
                return {"text": text, "written_by": "model"}
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            pass
    return {"text": by_rules(inv), "written_by": "rules"}
