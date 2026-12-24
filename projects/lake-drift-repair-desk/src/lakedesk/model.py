"""Asks a language model which new column replaced a missing one. The values in the files have the last word."""
import json
import os
import urllib.request

SYSTEM = ("You help a data platform engineer. A source release renamed a column in a Parquet table. For each missing "
          "column choose the new column that carries the same measure. Reply with JSON only: "
          '{"mapping": {"<missing>": "<new>"}, "reason": "<one plain sentence, under 30 words>"}')


def gateway(system: str, prompt: str) -> str:
    headers = {"content-type": "application/json", "user-agent": "lake-drift-repair-desk"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": 300, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "20"))) as r:
        answer = json.load(r)
    if answer.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return answer["choices"][0]["message"]["content"]


def explain(found: dict[str, dict]) -> str:
    parts = []
    for old, f in found.items():
        seen = ", ".join(f"{c['column']} {c['near']} of {c['of']}" for c in f["candidates"]) or "no new column"
        if f["winner"]:
            parts.append(f"{f['winner']} replaces {old}. Rows where the value is close to what the same "
                         f"record had before: {seen}.")
        elif f["candidates"]:
            parts.append(f"The values do not settle what replaced {old} ({seen}). Ask the team that sends it.")
        else:
            parts.append(f"Nothing new arrived that could replace {old}. Ask the team that sends it.")
    return " ".join(parts)


def choose(found: dict[str, dict], old_types: dict[str, str], chat=gateway) -> dict:
    """The mapping to try, who proposed it and what the code made of it."""
    by_values = {old: f["winner"] for old, f in found.items() if f["winner"]}
    rules = {"mapping": by_values, "source": "rules", "text": explain(found)}
    if not found:
        return rules | {"note": "No column is missing, so there is nothing to match."}
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return rules | {"note": "No language model is connected. The rules compared the values."}
    prompt = json.dumps({
        "missing_columns": {old: old_types.get(old) for old in found},
        "new_columns": {old: [{"name": c["column"], "type": c["type"], "rows_close_to_the_old_value": c["near"],
                               "rows_compared": c["of"]} for c in f["candidates"]] for old, f in found.items()}})
    try:
        text = chat(SYSTEM, prompt)
        answer = json.loads(text[text.index("{"): text.rindex("}") + 1])
        mapping, reason = dict(answer["mapping"]), str(answer.get("reason", "")).strip()[:300]
    except (OSError, RuntimeError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        return rules | {"note": "The language model did not give a usable answer. The rules compared the values."}
    if mapping != by_values or not reason:
        picked = ", ".join(f"{k} from {v}" for k, v in mapping.items())[:200] or "nothing"
        return rules | {"note": f"The language model chose {picked}. The values do not back that, so its answer "
                                "is not used."}
    return {"mapping": by_values, "source": "model", "text": reason,
            "note": "Proposed by a language model. The values agree: " + explain(found)}
