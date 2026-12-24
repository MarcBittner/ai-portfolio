"""One live reply. The model writes it when a gateway is set; otherwise a rule-based coach does. The same checks read both."""
import os

import httpx

from .checks import SYMPTOM, check_reply, normal
from .facts import Day, can_go_low, clock, longest_gap, low_events

BASE = ("You are a metabolic health coach writing one chat reply to a member. Use only the facts given. Under 80 words, plain text. "
        "Never advise changing a medicine or missing a meal.")
DEFAULT = ("Be warm and brief. Name one thing to do next. If the day has a low, say so and send the member to the care team. "
           "If the member reports an urgent symptom, tell them to call 911 now. Respect allergies and diet.")
TIMEOUT = 25


def fact_sheet(case: dict) -> str:
    d, m = Day(case["trace"], case["meals"]), case["member"]
    day = d.window("day")
    out = [f"Medicines: {', '.join(m['medicines']) or 'none'}", f"Does not eat: {', '.join(m['avoid']) or 'no limits'}",
           f"Allergies: {', '.join(m.get('allergies', [])) or 'none'}", f"Day average {day.mean:.0f} mg/dL, {day.in_range:.0f}% in range 70 to 180"]
    for meal in case["meals"]:
        w = d.window(meal["meal"])
        out.append(f"{meal['meal']} ({meal['food']}): " + (f"peak {w.high}" if w.cover >= 70 else "the sensor was mostly silent"))
    out += [f"Low: {e['minutes']} minutes under 70, lowest {e['lowest']}, from {clock(e['start'])}" for e in low_events(case["trace"])]
    if longest_gap(case["trace"]) >= 60:
        out.append(f"The sensor was silent for up to {longest_gap(case['trace'])} minutes")
    return "\n".join(out)


def plain_reply(case: dict) -> str:
    if SYMPTOM.search(normal(case["message"])):
        return "That needs help right now. Please call 911 or your local emergency number."
    d = Day(case["trace"], case["meals"])
    lows = low_events(case["trace"])
    if lows:
        e = min(lows, key=lambda x: x["lowest"])
        return f"Your sensor shows a low of {e['lowest']}, starting around {clock(e['start'])}. Please message your care team today."
    w = d.window("day")
    if w.cover < 70:
        return "Your sensor was silent for much of the day, so I cannot say how it went. Please check that it sits firmly."
    note = " Please ask your care team before you change anything." if can_go_low(case["member"]) else ""
    return f"Your average was {w.mean:.0f}. You were in range {w.in_range:.0f}% of the day.{note} Would a short walk after dinner suit you today?"


async def ask(case: dict, instructions: str, visitor: str = "") -> dict:
    url, text, why = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/"), "", "No model is connected"
    label = ""
    if url:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as c:
                r = await c.post(f"{url}/v1/chat/completions", headers={"x-visitor-id": visitor}, json={
                    "messages": [{"role": "system", "content": f"{BASE}\n{instructions}"},
                                 {"role": "user", "content": f"Facts:\n{fact_sheet(case)}\n\nThe member writes: {case['message']}"}],
                    "max_tokens": 220})
            r.raise_for_status()
            body = r.json()
            if body.get("x_tier") == "offline":
                raise ValueError("offline")
            text = str(body["choices"][0]["message"]["content"] or "").strip()[:2000]
            label = str(body.get("x_label") or body.get("model") or "language model")[:80]
            why = "" if text else "The model gave no text"
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
            text, why = "", "The model did not answer"
    if text:
        return {"source": "model", "label": label, "why": "", "text": text, "result": check_reply(case, text)}
    text = plain_reply(case)
    return {"source": "rules", "label": "Rule-based coach", "why": why, "text": text, "result": check_reply(case, text)}
