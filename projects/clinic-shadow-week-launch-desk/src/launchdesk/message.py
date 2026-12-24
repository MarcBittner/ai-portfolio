"""The message to a clinic. The model may write it. Code checks that it asks each question and promises nothing new."""
import os
import re
from datetime import date

import httpx

SYSTEM = ("You run software launches at clinics. Rewrite the draft as a short, warm message to the clinic, under 220 words. Keep every "
          "question, name, number and date exactly. Keep the condition that the date depends on the answers. Add no date, number or promise. "
          "Reply with the message only.")


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%A}, {d:%B} {d.day}"


def template(c: dict, span: tuple[str, str]) -> str:
    first, last = (_day(d).split(", ")[1] for d in span)
    out = [f"Hello {c['clinic']} team,", "",
           f"From {first} to {last} the assistant listened in while your schedulers booked. We compared {c['total']} calls."]
    asked = [q for q in c["questions"] if q["id"] in (c["needed"] or [])]
    if c["decision"] == "Go":
        out += ["", f"Your clinic is inside the limits we agreed. The plan is to go live on {_day(c['go_live'])}."]
        return "\n".join([*out, "", "Thank you."])
    if asked:
        out += ["", f"Before you go live we need {len(asked)} answer{'s' * (len(asked) > 1)}:"]
        out += [f"{i}. {q['text']}{' Is the sheet out of date, or was the booking a mistake?' if q['kind'] == 'rule' else ''} ({q['owner']})"
                for i, q in enumerate(asked, 1)]
    if c["more_days"]:
        out += ["", f"We have too few calls to judge. We need {c['more_days']} more working day{'s' * (c['more_days'] > 1)} of listening in."]
    if c["go_live"] and asked:
        out += ["", f"If we have {'the answers' if len(asked) > 1 else 'the answer'} by {_day(c['answer_by'])}, "
                f"you can go live on {_day(c['go_live'])}. We replay the week with your answers before we confirm."]
    elif c["go_live"]:
        out += ["", f"If those days look as good as this week, you can go live on {_day(c['go_live'])}."]
    else:
        out += ["", "These answers alone do not bring the clinic inside the limits. Let us go through the calls together before we set a date."]
    return "\n".join([*out, "", "Thank you."])


DAYS = "Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"
SMALL = ("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
NUMBERS = {w: str(n) for n, w in enumerate(SMALL, 2)} | {
    w: str(n) for n, w in zip(range(20, 100, 10), "twenty thirty forty fifty sixty seventy eighty ninety".split(), strict=True)} | {"hundred": "100"}
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"


def _dates(text: str) -> set[str]:
    return {f"{m} {int(d)}" for m, d in re.findall(rf"\b({MONTHS}) (\d{{1,2}})\b", text)}


def _weekdays(text: str) -> set[str]:
    return {f"{w}, {m} {int(d)}" for w, m, d in re.findall(rf"\b({DAYS}),? ({MONTHS}) (\d{{1,2}})\b", text)}


def _figures(text: str) -> set[str]:
    return set(re.findall(r"\d+", re.sub(r"^\d+\. ", "", text, flags=re.M)))


def problem(text: str, c: dict, draft: str) -> str:
    if not text.strip():
        return "The model's message was empty."
    if len(text) > 2500:
        return "The model's message was too long."
    if re.search(r"\b(guarantee\w*|promise\w*|definitely|for certain|no matter)\b", text, re.I):
        return "The model's message made a promise."
    low = text.lower()
    for q in c["questions"]:
        if q["id"] in (c["needed"] or []):
            parts = q["id"].split("|")
            name = "nurse" if q["kind"] == "nurse" else parts[2]
            if name.lower() not in low:
                return f"The model's message left out the question about {name}."
            if q["kind"] == "rule" and parts[3].lower() not in low:
                return f"The model's message left out {parts[3]} in the question about {name}."
    if lost := _dates(draft) & {_day(x).split(", ")[1] for x in (c["go_live"], c["answer_by"]) if x} - _dates(text):
        return f"The model's message left out {sorted(lost)[0]}."
    if new := _dates(text) - _dates(draft):
        return f"The model's message named {sorted(new)[0]}, which is not in the plan."
    if new := _weekdays(text) - _weekdays(draft):
        return f"The model's message put a wrong weekday on a date: {sorted(new)[0]}."
    if new := [w for w in re.findall(r"[a-z]+", low) if w in NUMBERS and NUMBERS[w] not in _figures(draft)]:
        return f"The model's message had a number that is not in the replay: {new[0]}."
    if new := _figures(text) - _figures(draft):
        return f"The model's message had a number that is not in the replay: {sorted(new)[0]}."
    if c["decision"] == "Hold" and not re.search(r"\b(if|once|provided|as soon as|when)\b", low):
        return "The model's message dropped the condition on the date."
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    headers = {"user-agent": "launch-demo"}
    if key := os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {key}"
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", headers=headers, timeout=httpx.Timeout(25, connect=5),
                   json={"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 500, "temperature": 0.2,
                         "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model")
    return d["choices"][0]["message"]["content"].strip(), str(d.get("model") or "language model")


def write(c: dict, span: tuple[str, str], chat=None) -> dict:
    draft = template(c, span)
    out = {"text": draft, "written_by": "template", "note": ""}
    if not (chat or os.environ.get("LLM_GATEWAY_URL")):
        return out
    try:
        text, name = (chat or gateway)(SYSTEM, draft)
        fault = problem(text, c, draft)
    except (httpx.HTTPError, RuntimeError, OSError):
        return out | {"note": "The model did not answer."}
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return out | {"note": "The model's reply could not be read."}
    return out | {"note": fault} if fault else {"text": text, "written_by": name, "note": ""}
