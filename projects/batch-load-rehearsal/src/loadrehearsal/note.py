"""The answer for the client about one batch. A model may word it; code decides whether it may be shown."""

import json
import os
import re
from datetime import date

import httpx

SYSTEM = (
    "You write a short factual note to a client about one production batch. Use only the records given. "
    'Reply with JSON only: {"sentences":[{"text":"...","records":["id"]}]}. One to six sentences. Each sentence lists '
    "the ids of the records it is based on. Copy numbers and dates exactly as given. Name every record marked "
    "over_limit and say it is over its limit. Give no cause, no advice and no judgement of safety. Plain words."
)
JUDGES = re.compile(r"\b(safe|unsafe|harmless|harmful|dangerous|recall|because|caused?|due to|guarantee\w*)\b", re.I)

PASSED, WITHIN = re.compile(r"\bpass(ed|es)?\b", re.I), re.compile(r"\b(within|below|under)\b", re.I)
OVER, NEGATED = re.compile(r"\b(over|above|exceed\w*)\b", re.I), re.compile(r"\b(not|never)\b|n't", re.I)


def day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def facts(batch: dict, loaded: bool) -> dict | None:
    state, events = (batch["after"], batch["events_after"]) if loaded else (batch["before"], batch["events_before"])
    if not state:
        return None
    records = []
    for e in events:
        r = {"id": e["record_id"], "what": e["kind"], "date": day(e["at"]), "detail": e["label"]}
        if e["amount"] is not None:
            r["value"] = f"{e['amount']:,g} {e['unit']}" if e["kind"] != "order" else f"{e['amount']:,g} units"
        if e["limit"] is not None:
            r |= {"limit": f"{e['limit']:g} {e['unit']}", "over_limit": e["over"]}
        records.append(r)
    return {
        "batch": batch["batch_id"],
        "product": state["product"],
        "answer": state["answer"],
        "records": records,
        "gaps": batch["gaps"] if loaded else [],
    }


def plain(f: dict) -> list[dict]:
    """The rule-based wording: one sentence per kind of record, nothing left out."""
    by, out = {}, []
    for r in f["records"]:
        by.setdefault(r["what"], []).append(r)

    def say(text, rows):
        out.append({"text": text, "records": [r["id"] for r in rows]})

    for r in by.get("order", []):
        say(f"Batch {f['batch']} is an order for {r['value']} of {r['detail']}.", [r])
    for r in by.get("filled", []):
        say(f"It was filled on {r['date']}, with {r['value']} good.", [r])
    for r in by.get("lab test", []):
        say(
            f"The {r['detail'].lower()} test read {r['value']}, {'over' if r['over_limit'] else 'within'} the limit of "
            f"{r['limit']} (reported {r['date']}).",
            [r],
        )
    for r in by.get("shipped", []):
        say(
            f"It left the cold store on {r['date']}. The highest temperature was {r['value']}, "
            f"{'over' if r['over_limit'] else 'within'} the limit of {r['limit']}.",
            [r],
        )
    if by.get("complaint"):
        rows = by["complaint"]
        say(f"Complaints on record: {len(rows)} ({'; '.join(r['detail'] for r in rows)}).", rows)
    return out


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)}


def problem(sentences, f: dict) -> str:
    """Why this wording may not be shown, or an empty string."""
    if not isinstance(sentences, list) or not 1 <= len(sentences) <= 6:
        return "it was not one to six sentences"
    by_id, cited = {r["id"]: r for r in f["records"]}, set()
    for s in sentences:
        if not isinstance(s, dict) or not isinstance(s.get("text"), str) or not isinstance(s.get("records"), list):
            return "a sentence came without its records"
        text, ids = s["text"], s["records"]
        if not ids or not all(isinstance(i, str) and i in by_id for i in ids):
            return "a sentence named a record this batch does not have"
        if len(text) > 400:
            return "a sentence was too long"
        rows = [by_id[i] for i in ids]
        allowed = numbers(json.dumps([rows, f["batch"], f["product"]], ensure_ascii=False)) | {str(len(rows))}
        extra = numbers(text) - allowed
        if extra:
            return f"the number {sorted(extra)[0]} is not in the records it names"
        if JUDGES.search(text):
            return f"it used the word '{JUDGES.search(text)[0]}', which the records cannot support"
        over = [r["id"] for r in rows if r.get("over_limit")]
        if OVER.search(text) and not NEGATED.search(text) and not over:
            return "it said over the limit, and none of the records it names is"
        if PASSED.search(text) and any(r.get("over_limit") for r in f["records"]):
            return "it said passed, and this batch has a record over its limit"
        if over and WITHIN.search(text) and not OVER.search(text):
            return f"it said {over[0]} is within the limit, and it is over its limit"
        for r in rows:
            if r.get("over_limit") and OVER.search(text) and not NEGATED.search(text):
                cited.add(r["id"])
    left_out = [r["id"] for r in f["records"] if r.get("over_limit") and r["id"] not in cited]
    return f"it did not say that {left_out[0]} is over its limit" if left_out else ""


def gateway(f: dict, visitor: str) -> tuple[list, str]:
    key, model = os.environ.get("LLM_API_KEY"), os.environ.get("LLM_MODEL")
    body = {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps(f, ensure_ascii=False)},
        ],
        "max_tokens": 700,
    }
    if model:
        body["model"] = model
    headers = {"x-visitor-id": visitor} | ({"authorization": f"Bearer {key}"} if key else {})
    r = httpx.post(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        json=body,
        headers=headers,
        timeout=httpx.Timeout(20, connect=4),
    )
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    text = d["choices"][0]["message"]["content"]
    label = d.get("x_label") or d.get("x_tier") or model or "language model"
    return json.loads(text[text.index("{") : text.rindex("}") + 1])["sentences"], str(label)


def write(f: dict, visitor: str = "", allowed: bool = True, chat=gateway) -> dict:
    why, sent = "No model is connected.", None
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        if not allowed:
            why = "The limit on model calls is reached."
        else:
            sent = f
            try:
                sentences, label = chat(f, visitor)
                fault = problem(sentences, f)
                if not fault:
                    return {
                        "sentences": [{"text": s["text"], "records": s["records"]} for s in sentences],
                        "gaps": f["gaps"],
                        "answer": f["answer"],
                        "by": "model",
                        "label": label,
                        "why": "",
                        "sent": sent,
                    }
                why = f"The model's wording was refused: {fault}."
            except (httpx.HTTPError, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
                why = "The model did not answer in a usable form."
    return {
        "sentences": plain(f),
        "gaps": f["gaps"],
        "answer": f["answer"],
        "by": "rules",
        "label": "Fixed wording",
        "why": why,
        "sent": sent,
    }
