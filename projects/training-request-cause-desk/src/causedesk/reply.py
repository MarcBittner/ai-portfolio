"""Drafts the answer to the sponsor. A model may word it; the decision and every number come from the engine."""
import re

from pydantic import BaseModel

from . import model
from .engine import Assessment, Request, _pct
from .notes import flat

SYSTEM = (
    "You are a performance consultant answering a sponsor who asked for a training course. Be warm, direct and brief. "
    "Use only the facts given. Copy the decision sentence word for word. Write every number as digits exactly as "
    "given and add no other number. Promise nothing that the facts do not say. Plain text, under 170 words.")
SPELLED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty"
                     r"|sixty|seventy|eighty|ninety|hundred|thousand|million|half|third|quarter|twice|double)\b", re.IGNORECASE)
PROMISE = re.compile(r"\b(we will|we'll|we can|happy to|let's|going ahead|go ahead|start(ing)?)\b[^.]*"
                     r"\b(build|design|develop|creat|deliver|start|with)\w*\b[^.]*\bcourse\b", re.IGNORECASE)

REFUSES = re.compile(r"\bnot\b|n't\b|\binstead of\b|\brather than\b", re.IGNORECASE)


class Reply(BaseModel):
    text: str
    writer: str
    check: str
    used_model: bool


def facts(req: Request, a: Assessment) -> list[str]:
    lines = [f"What we looked at: {req.metric}. It is {_pct(a.rate)} today and the target is {_pct(a.target)}."]
    course = a.option("course")
    if course.like_yes is not None:
        lines.append(f"People who took the last course score {_pct(course.raw_yes)} and the others "
                     f"{_pct(course.raw_no)}. Like for like it is {_pct(course.like_yes)} and {_pct(course.like_no)}.")
    lines.append(a.reason)
    lines += [f"Next, {s.owner}: {s.text}" for s in a.next_steps if s.kind != "tell"]
    saved = a.seat_hours_asked - a.seat_hours
    if saved > 0 and not a.held and a.decision != "not_ready":
        lines.append(f"This keeps {saved:,} working hours out of the classroom.")
    return lines


def template(req: Request, a: Assessment) -> str:
    return "\n\n".join([f"Thank you for bringing us '{req.title}'.", a.headline, *facts(req, a)])


def problem(text: str, given: str, a: Assessment) -> str:
    plain = flat(text)
    if flat(a.headline) not in plain:
        return "it did not state the decision word for word"
    numbers = set(re.findall(r"\d+(?:[.,]\d+)*", given))
    made_up = [n for n in re.findall(r"\d+(?:[.,]\d+)*", plain) if n not in numbers]
    if made_up:
        return f"it used a number that is not in the facts: {made_up[0]}"
    allowed = {w.lower() for w in SPELLED.findall(given)}
    spelled = [w for w in SPELLED.findall(plain) if w.lower() not in allowed]
    if spelled:
        return f"it used an amount that is not in the facts: {spelled[0]}"
    rest = plain.replace(flat(a.headline), "")
    promises = [s for s in re.split(r"(?<=[.!?])\s", rest) if PROMISE.search(s) and not REFUSES.search(s)]
    if a.decision not in ("build", "fix_then_build") and promises:
        return "it promised a course the evidence does not back"
    if len(plain.split()) > 260:
        return "it was too long"
    return ""


def write(req: Request, a: Assessment, visitor: str = "", chat=None) -> Reply:
    plain = template(req, a)
    chat = chat or model.connected()
    if chat is None:
        return Reply(text=plain, writer="Written from a template. No model is connected.", check="", used_model=False)
    given = "\n".join([f"Request: {req.title}", f"Decision sentence: {a.headline}", *facts(req, a)])
    try:
        text, label = chat(SYSTEM, given, visitor)
    except model.FAILURES:
        return Reply(text=plain, writer="Written from a template. The model did not answer.", check="",
                     used_model=False)
    wrong = problem(text, given, a)
    if wrong:
        return Reply(text=plain, writer=f"Written from a template. The draft from {label} was thrown away.",
                     check=f"Thrown away because {wrong}.", used_model=False)
    return Reply(text=text, writer=f"Worded by {label}.", used_model=True,
                 check="Checked: the decision is word for word and every number comes from the results.")
