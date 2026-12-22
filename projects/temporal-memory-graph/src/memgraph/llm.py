import json
import os
import re
import urllib.request

from .extract import RELATIONS, STATUSES

SYSTEM = ("Extract facts from the note as a JSON array of objects with keys subject, relation, object. "
          f"Allowed relations: {', '.join(RELATIONS)}. has_status objects are one of: {', '.join(STATUSES)}. "
          "Copy names exactly as written in the note. Use You for the writer. Reply with the JSON array only.")


def propose(body: str, visitor: str) -> tuple[list, str]:
    """Returns (proposals, label). An empty list with a reason when no model answers."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return [], "no model is configured"
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": body}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            data = json.loads(r.read())
        text = data["choices"][0]["message"]["content"]
        items = json.loads(re.search(r"\[.*\]", text, re.DOTALL).group(0))
        return items[:12], str(data.get("x_label") or "shared model")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        return [], f"the model did not give a usable answer ({type(exc).__name__})"
