"""The model's only job: phrase the result for a VP of Engineering. It goes through the shared
free LLM gateway when LLM_GATEWAY_URL is set; any number in its text must appear in the
computed facts or the text is rejected for the template. The label says who answered."""

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You write three plain sentences for a VP of Engineering summarising an automation "
          "engagement. Use only the facts given. Do not add numbers, names or promises.")


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def _gateway(facts: str, visitor: str) -> tuple[str, str, str]:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": facts}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "30"))) as r:  # noqa: S310
        d = json.loads(r.read())
    return d["choices"][0]["message"]["content"], d.get("x_tier", ""), d.get("x_label", "")


def narrate(template: str, visitor: str = "") -> dict:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": template, "source": "template",
                "label": "Computed summary (no model configured)."}
    try:
        text, tier, label = _gateway(template, visitor)
    except urllib.error.HTTPError as exc:
        why = "visitor limit reached" if exc.code == 429 else f"gateway HTTP {exc.code}"
        return {"text": template, "source": "template", "label": f"Computed summary ({why})."}
    except (urllib.error.URLError, OSError, KeyError, ValueError, IndexError, TimeoutError):
        return {"text": template, "source": "template",
                "label": "Computed summary (gateway unreachable)."}
    if tier == "offline":
        return {"text": template, "source": "template",
                "label": "Computed summary (the gateway had no model available)."}
    if not _numbers(text) <= _numbers(template):
        return {"text": template, "source": "template",
                "label": "Computed summary (model text rejected: it stated a number "
                         "that was not computed)."}
    shown = label or ("Answered by a free hosted model." if tier == "free"
                      else f"Answered by the {tier} tier.")
    return {"text": text.strip(), "source": f"gateway:{tier}", "label": shown}
