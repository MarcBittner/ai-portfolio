"""A short stylist note over the retrieved items, written by a model and checked by code."""

import json
import os
import re
import urllib.request
from collections.abc import Callable

GATEWAY = "https://llm-gateway.demo.tanglement.ai"


def template(query: str, results: list[dict]) -> str:
    lead, rest = results[0], results[1:3]
    note = f"Start with the {lead['title']} by {lead['brand']} (${lead['price']})."
    if rest:
        note += " Also worth a look: " + " and ".join(f"{r['title']} (${r['price']})" for r in rest) + "."
    return note


def problems(note: str, results: list[dict], catalog_titles: list[str]) -> list[str]:
    found = []
    allowed = {r["title"].lower() for r in results}
    text = note.lower()
    if not any(t in text for t in allowed):
        found.append("names none of the items shown")
    if any(t.lower() in text and t.lower() not in allowed for t in catalog_titles):
        found.append("names an item that is not in the results")
    prices = {r["price"] for r in results}
    if any(int(p) not in prices for p in re.findall(r"\$\s?(\d+)", note)):
        found.append("quotes a price that no shown item has")
    return found


def gateway(prompt: str) -> tuple[str, str]:
    url = os.environ.get("LLM_GATEWAY_URL", GATEWAY).rstrip("/")
    body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": 90, "temperature": 0.3}
    request = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=25) as response:
        data = json.load(response)
    return data["choices"][0]["message"]["content"].strip(), data.get("x_label") or data.get("model", "model")


def note(query: str, results: list[dict], catalog_titles: list[str],
         chat: Callable[[str], tuple[str, str]] = gateway) -> dict:
    listed = "\n".join(f"- {r['title']} by {r['brand']}, ${r['price']}: {r['description']}" for r in results[:3])
    prompt = (f"A shopper asked for: {query!r}.\nThese are the only items you may mention:\n{listed}\n"
              "Write two short sentences as their stylist. Use exact item names and prices. "
              "Do not invent items.")
    try:
        text, label = chat(prompt)
    except (OSError, ValueError, KeyError, IndexError):
        return {"text": template(query, results), "source": "Template: the model could not be reached.",
                "rejected": []}
    failed = problems(text, results, catalog_titles)
    if failed:
        return {"text": template(query, results),
                "source": "Template: the model's note failed the check and was not shown.", "rejected": failed}
    return {"text": text, "source": f"Written by {label}. Passed the item and price check.", "rejected": []}
