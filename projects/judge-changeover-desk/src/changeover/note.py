"""The note a customer's leaders get with a released page. A model may word it; code decides whether it may be read."""
import asyncio
import os
import re
import time

import httpx

from .words import signed, span

METHOD = {
    "as_is": "The new scoring model reads this skill as the old one did",
    "bridge": "The scoring model changed, and its scores were put back on the old scale",
    "rescore": "The scoring model changed, and the earlier weeks were scored again with the new one",
    "keep": "This skill is still scored by the old scoring model",
    "new_series": "The scoring model changed, and the earlier sessions are deleted",
}
SYSTEM = (
    "You write a short note, two to four sentences, to business leaders about one line on their team's skills page. "
    "Use only the facts given. Copy numbers exactly as given, in digits. Include the sentence under 'Must say' word for word. "
    "Say that the scoring model is why there is a note. Do not name or rank people. Do not give advice. Plain text only."
)
RISE = r"\b(improv\w*|better|gain\w*|rose|risen|increas\w*|grew|grown|climb\w*|progress\w*|up)\b"
FALL = r"\b(declin\w*|worse\w*|drop\w*|fell|fallen|decreas\w*|down|slipp\w*|lower)\b"
SPELLED = (r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half|double\w*|twice|dozen|percent|third|quarter|"
           r"twenty|thirty|forty|fifty|hundred)\b")


LONGEST = 20  # seconds for one model answer


class Unavailable(Exception):
    pass


class DayCap:
    """Model calls left today. In memory, so a restart starts the count again."""

    def __init__(self, limit: int, clock=time.time):
        self.limit, self.clock, self.day, self.used = limit, clock, None, 0

    def take(self) -> bool:
        day = int(self.clock() // 86400)
        if day != self.day:
            self.day, self.used = day, 0
        self.used += 1
        return self.used <= self.limit


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def facts(cell: dict, customer: str, start: int, last: int) -> dict:
    line = next(ln["plan"] for ln in cell["lines"] if ln["customer"] == customer)
    weeks = f"Week {start}" if start == last else f"Weeks {start} to {last}"
    if line["word"] == "new series":
        must = f"A new series starts in week {start} and is not compared with earlier weeks."
    elif line["word"] == "hidden":
        must = "The group is too small to show."
    elif line["word"] == "no clear change":
        must = f"There is no clear change ({signed(line['change'])} points, range {span(line)})."
    else:
        must = f"The team is {line['word']} {signed(line['change'])} points (range {span(line)})."
    return {"customer": customer, "skill": cell["skill"], "work": cell["work"], "weeks": weeks, "must": must,
            "why": METHOD[line["method"]], "word": line["word"], "people": line["people"], "before": f"{start - 4} to {start - 1}"}


def template(f: dict) -> str:
    against = "" if f["word"] in ("new series", "hidden") else f" {f['weeks']} are compared with weeks {f['before']}, person by person."
    return f"{f['skill']}, {f['work'].lower()} teams. {f['why']}. {f['must']}{against}"


def fault(text: str, f: dict, people: list[str]) -> str | None:
    """Why a draft may not be shown, or None."""
    flat = " ".join(text.split()).replace("-", "−")
    must = f["must"].replace("-", "−")
    if must.lower() not in flat.lower():
        return "it left out or changed the result"
    rest = re.sub(re.escape(must), " ", flat, flags=re.IGNORECASE)
    given = " ".join([f["skill"], f["work"], f["weeks"], f["must"], f["why"], f["before"], str(f["people"])]).replace("-", "−")
    known = set(re.findall(r"\d+(?:\.\d+)?", given))
    extra = [n for n in re.findall(r"\d+(?:\.\d+)?", rest) if n not in known]
    if extra:
        return f"it used a number that is not in the data ({extra[0]})"
    if m := re.search(SPELLED, rest, re.IGNORECASE):
        return f"it spelled out a number (“{m[0]}”)"
    for word, claims in (("up", RISE), ("down", FALL)):
        if f["word"] != word and (m := re.search(claims, rest, re.IGNORECASE)):
            return f"it said “{m[0]}”, which the scores do not support"
    if not re.search(r"scoring model|new model|judge", rest, re.IGNORECASE):
        return "it did not say that the scoring model is the reason"
    if any(re.search(rf"(?<!\w){re.escape(p.replace('-', '−'))}(?!\w)", flat, re.IGNORECASE) for p in people):
        return "it named a person"
    if len(flat) > 900:
        return "it was too long"
    return None


async def ask(f: dict) -> tuple[str, str]:
    lines = [f"Customer: {f['customer']}", f"Skill: {f['skill']} ({f['work']} teams)", f"Period: {f['weeks']}",
             f"Compared with: weeks {f['before']}", f"Reason for the note: {f['why']}.", f"Must say: {f['must']}"]
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}],
            "max_tokens": 300}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"user-agent": "judge-changeover-desk"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions"
    try:
        # httpx limits each read; a model that sends a byte now and then needs a limit on the whole answer.
        async with asyncio.timeout(LONGEST), httpx.AsyncClient(timeout=LONGEST) as client:
            reply = await client.post(url, json=body, headers=headers)
            reply.raise_for_status()
            data = reply.json()
        if data.get("x_tier") == "offline":
            raise Unavailable
        text = data["choices"][0]["message"]["content"].strip()
        return text, str(data.get("x_label") or data.get("model") or "language model")[:60]
    except (TimeoutError, httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise Unavailable from error


async def write(f: dict, people: list[str], cap: DayCap) -> dict:
    plain = {"text": template(f), "source": "fixed wording"}
    if not configured():
        return plain | {"why": "No language model is connected, so this is the fixed wording."}
    if not cap.take():
        return plain | {"why": "Today’s model calls are used up, so this is the fixed wording."}
    try:
        text, label = await ask(f)
    except Unavailable:
        return plain | {"why": "The language model did not answer, so this is the fixed wording."}
    if wrong := fault(text, f, people):
        return plain | {"why": f"The model’s draft was refused: {wrong}. This is the fixed wording."}
    return {"text": text, "source": label, "why": f"Written by {label}. Code checked its numbers and its claim against the page."}
