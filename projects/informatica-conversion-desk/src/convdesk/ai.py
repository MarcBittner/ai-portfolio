"""Ask a model to draft one expression the library does not cover. The row test decides, not the model."""
import json
import os
import urllib.request

SYSTEM = ("You convert one Informatica PowerCenter expression to one Snowflake SQL expression. "
          "REPLACESTR(flag, input, old1, old2, new) replaces every old string in input with new. "
          "Use only the given column names and REPLACE, REGEXP_REPLACE, TRANSLATE, TRIM, COALESCE. "
          "Answer with the expression only: no SELECT, no alias, no explanation.")


def draft(informatica: str, columns: list, visitor: str = "") -> dict:
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        raise RuntimeError("no model is configured here")
    body = {"messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": f"Columns: {', '.join(columns)}\nExpression: {informatica}"}],
            "max_tokens": 80}
    req = urllib.request.Request(base.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor,
                                          "user-agent": "informatica-conversion-desk"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            data = json.load(r)
        if data.get("x_tier") == "offline":
            raise RuntimeError("no model is available right now")
        text = data["choices"][0]["message"]["content"]
    except (OSError, KeyError, IndexError, ValueError):
        raise RuntimeError("the model did not answer") from None
    text = text.strip().strip("`").removeprefix("sql").strip()
    return {"expression": text, "model": data.get("x_label") or data.get("x_tier") or "language model"}
