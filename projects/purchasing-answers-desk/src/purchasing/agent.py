"""Reads a question into one tool call. A model may choose the tool; code checks the choice and runs it."""
import json
import os
import re
import string
import time
import urllib.request
from collections import deque
from pathlib import Path

from . import semantic

PROMPT_VERSION = "route-v1"
PROMPT = string.Template((Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.txt").read_text()).substitute(
    metrics=", ".join(f"{key} ({m['means'].lower()})" for key, m in semantic.METRICS.items()))
# The free model runs on a CPU: a first answer often takes 10 to 45 seconds.
MODEL_SECONDS = 45
RECENT: deque = deque(maxlen=200)


def has(text, word):
    return re.search(rf"\b{re.escape(word)}\b", text) is not None


def longest(text, table):
    hits = [(len(word), key) for key, words in table.items() for word in words if has(text, word)]
    return max(hits)[1] if hits else None


def filters_in(text):
    """Names are read by code, not by the model, so a model cannot drop or swap one."""
    found = {key: longest(text, values) for key, values in semantic.FILTERS.items()}
    return {k: v for k, v in found.items() if v}


def period_in(text):
    return 13 if re.search(r"quarter|13 weeks|three months|3 months", text) else 4


def by_words(text):
    metric = longest(text, {k: m["words"] for k, m in semantic.METRICS.items()})
    ticketish = any(has(text, w) for w in semantic.LAYER["ticket_words"])
    if ticketish and metric not in ("ticket_rate", "approval_days"):
        return {"tool": "search_tickets"}
    if metric is None:
        return {"tool": "none"}
    split = longest(text, {k: s["words"] for k, s in semantic.SPLITS.items()}) or "week"
    return {"tool": "query_metric", "metric": metric, "split": split, "weeks": period_in(text)}


def by_model(question, visitor):
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": question}],
                         "max_tokens": 80, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "purchasing-answers-desk"})
    with urllib.request.urlopen(request, timeout=MODEL_SECONDS) as response:
        reply = json.load(response)
    text = reply["choices"][0]["message"]["content"]
    return json.loads(text[text.index("{"):text.rindex("}") + 1]), reply.get("model", "model")


def valid(call):
    """The structured output is held to the schema; anything else is thrown away."""
    if call.get("tool") in ("search_tickets", "none"):
        return {"tool": call["tool"]}
    if (call.get("tool") == "query_metric" and call.get("metric") in semantic.METRICS
            and call.get("split") in semantic.SPLITS and call.get("weeks") in semantic.PERIODS):
        return {k: call[k] for k in ("tool", "metric", "split", "weeks")}
    return None


def model_configured():
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def route(question, visitor="anon", model=None):
    text = question.lower()
    undefined = next((w for w in semantic.LAYER["not_defined"] if has(text, w)), None)
    if undefined:
        return {"tool": "none", "undefined": undefined}, "the list of undefined terms"
    words = by_words(text)
    if model is None and not model_configured():
        return words, "word matching"
    # Words that name a defined number decide it; the model reads only what the words cannot.
    if words["tool"] != "none":
        return words, "word matching"
    try:
        reply, name = (model or by_model)(question, visitor)
        call = valid(reply)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, ArithmeticError):  # A model that is down or talking nonsense leaves the word matching result.
        return words, "word matching, the model did not answer"
    return (call, f"{name}, prompt {PROMPT_VERSION}") if call else (words, f"word matching, {name} gave no tool call")


def show(value, kind):
    if value is None:
        return "no data"
    if kind == "money":
        return f"${value:,.0f}"
    if kind == "percent":
        return f"{value * 100:.1f}%"
    if kind == "days":
        return f"{value:.1f} days"
    return f"{value:,}"


def sentence(result):
    who = ", ".join(result["filters"].values()) or "all labs"
    text = f"{result['label']} for {who}, last {result['weeks']} weeks: {show(result['total'], result['format'])}."
    if result["split"] != "week" and len(result["rows"]) > 1:
        (top, high), (bottom, low) = result["rows"][0], result["rows"][-1]
        text += f" Highest: {top} at {show(high, result['format'])}. Lowest: {bottom} at {show(low, result['format'])}."
    return text


def ask(warehouse, role, question, visitor="anon", model=None, record=True):
    began = time.perf_counter()
    text = question.lower()
    call, read_by = route(question, visitor, model)
    answer = {"question": question, "read_by": read_by, "call": call}
    try:
        if call["tool"] == "query_metric":
            result = semantic.query(warehouse, role, call["metric"], call["split"], call["weeks"], filters_in(text))
            call["filters"] = result["filters"]
            answer.update(status="answered", message=sentence(result), result=result)
        elif call["tool"] == "search_tickets":
            result = semantic.search_tickets(warehouse, role, question, filters_in(text))
            call["filters"] = result["filters"]
            topics = ", ".join(f"{n} {topic.lower()}" for topic, n in result["topics"])
            message = (f"{result['matched']} of {result['searched']} tickets match: {topics}." if result["matched"]
                       else f"None of {result['searched']} tickets match.")
            answer.update(status="answered", message=message, search=result)
        else:
            word = call.get("undefined")
            answer.update(status="refused", message=(
                f"\"{word}\" is not a defined number, so no answer is given." if word
                else "No defined number answers this."), defined=[m["label"] for m in semantic.METRICS.values()])
    except semantic.Denied as denial:
        answer.update(status="denied", message=str(denial))
    answer["ms"] = round((time.perf_counter() - began) * 1000, 1)
    if record:
        RECENT.append({"status": answer["status"], "ms": answer["ms"], "model": "prompt " in read_by})
    return answer


def monitoring():
    times = sorted(r["ms"] for r in RECENT)
    return {"asked": len(RECENT), **{s: sum(r["status"] == s for r in RECENT) for s in ("answered", "refused", "denied")},
            "model_routed": sum(r["model"] for r in RECENT), "median_ms": times[len(times) // 2] if times else None}
