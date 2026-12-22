"""The service agent: pick a topic, check who is calling, run that topic's actions, answer only from what they return."""
import json
import os
import re
import urllib.request

from .insights import rows
from .resolve import phone
from .retriever import THRESHOLD, search

TOPICS = {
    "Order status": {
        "match": r"\b(where|status|arriv\w*|track\w*|shipped)\b",
        "instructions": "Only for a caller matched to exactly one profile. Read the newest order. Never guess a date.",
        "actions": ["identify_caller", "get_latest_order"],
    },
    "Open cases": {
        "match": r"\b(case|ticket|repair status|claim)\b",
        "instructions": "Only for a caller matched to exactly one profile. List open cases by subject.",
        "actions": ["identify_caller", "get_open_cases"],
    },
    "Policy question": {
        "match": r".",
        "instructions": "Answer from a retrieved article and cite it. With no good match, hand off.",
        "actions": ["search_knowledge"],
    },
}


def topic_for(utterance: str) -> str:
    return next(name for name, t in TOPICS.items() if re.search(t["match"], utterance.lower()))


def handoff(reason: str) -> dict:
    return {"outcome": "handoff", "answer": f"I am connecting you to a service rep. Reason: {reason}."}


def run(utterance: str, caller: str, profiles: list[dict], db) -> dict:
    topic = topic_for(utterance)
    trace = [f"Topic: {topic}"]
    result = {"topic": topic, "profile": None, "chunks": [], "trace": trace}

    if topic == "Policy question":
        found = search(utterance)
        result["chunks"] = found
        trace.append(f"search_knowledge: {len(found)} chunks, best score {found[0]['score'] if found else 0}")
        if not found or found[0]["score"] < THRESHOLD:
            return result | handoff("no article answers this")
        return result | {"outcome": "answered", "answer": f"{found[0]['text']} (Source: {found[0]['title']}, {found[0]['chunk']})"}

    number = phone(caller)
    hits = [p for p in profiles if number and number in p["phones"]]
    trace.append(f"identify_caller: {number or 'no number'} matches {len(hits)} profile(s)")
    if len(hits) != 1:
        return result | handoff("I cannot tell which customer is calling" if hits else "this number is not on any profile")
    who = hits[0]
    result["profile"] = who["id"]
    scope = "JOIN profile_link l ON l.record_id = t.record_id WHERE l.profile_id = ?"
    if topic == "Order status":
        found = rows(db, f"SELECT t.* FROM sales_order t {scope} ORDER BY t.days_ago LIMIT 1", (who["id"],))
        trace.append(f"get_latest_order: {found[0]['order_id'] if found else 'none'}")
        if not found:
            return result | handoff("there is no order on this profile")
        o = found[0]
        answer = f"Your order {o['order_id']} ({o['item']}) status is: {o['status']}."
        return result | {"outcome": "answered", "answer": answer, "records": [o["record_id"]]}
    found = rows(db, f"SELECT t.* FROM service_case t {scope} AND t.is_open = 1", (who["id"],))
    trace.append(f"get_open_cases: {len(found)}")
    answer = "Open cases: " + "; ".join(f"{c['case_id']} {c['subject']}" for c in found) + "." if found else "You have no open cases."
    return result | {"outcome": "answered", "answer": answer, "records": [c["record_id"] for c in found]}


def figures(text: str) -> set[str]:
    words = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "thirty", "sixty", "ninety"}
    return set(re.findall(r"\d+", text)) | {w for w in re.findall(r"[a-z]+", text.lower()) if w in words}


def rephrase(answer: str, visitor: str) -> tuple[str, str]:
    """Optional model wording. Kept only if it has exactly the same numbers and ids as the checked answer."""
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return answer, "fixed wording (no model configured)"
    system = ("Reword this customer service reply in a warm, plain voice. Keep every number, id, status and source "
              "exactly. Add nothing. Reply with the reworded text only.")
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": answer}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "unified-profile-agent-bench"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.load(r)
        if d.get("x_tier") == "mock":
            return answer, "fixed wording (no model available)"
        text = d["choices"][0]["message"]["content"].strip()
    except (OSError, ValueError, KeyError, IndexError, AttributeError):
        return answer, "fixed wording (model call failed)"
    if not text or figures(text) != figures(answer):
        return answer, "fixed wording (model draft changed a figure)"
    return text, "model wording, figures checked"
