"""Turns a client's sentence into a check. A model may read it, and code decides whether the reading is used."""
import json
import os
import re

import httpx
from pydantic import ValidationError

from .check import says, verify
from .model import Check
from .script import Script, ScriptError

PERSON = re.compile(r"\b(person|human|hand[- ]?over|live agent|someone)\b", re.I)
VERB = r"(?i)\b(over|above|more than|exceed\w*|greater than|beyond|under|below|less than|at least|up to|at most)\b"
STOP = set("the a an of to for and or is are be before after until when only never always must not no customer "
           "customers agent one it by its with without get talk talks about any over under more than save new run".split())
SYSTEM = (
    "You turn one sentence from a client into one JSON object that tests a service agent. Use only names from the lists. "
    'Kinds: {"kind":"only_when","action":NAME,"condition":COND} when an action needs a condition; '
    '{"kind":"person_near","steps":N} when a person must be close; '
    '{"kind":"from_variable","action":NAME,"input":INPUT,"variable":VAR} when an input must come from a variable. '
    "COND says when the action IS allowed, like @variables.x == True or @variables.n <= 5, joined by and/or. "
    "Use only numbers from the sentence. Answer with the JSON object and nothing else."
)


COUNTED = re.compile(r"\d\s*(days?|weeks?|months?|years?|hours?|minutes?|times|attempts?|items?|orders?|percent|%)", re.I)
SMALL = {w: str(i) for i, w in enumerate("two three four five six seven eight nine ten".split(), 2)}


class NotRead(ValueError):
    pass


def words(text: str) -> set[str]:
    found = re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).replace("_", " ").lower())
    return {w[:5].rstrip("s") for w in found if w not in STOP and len(w) > 2}


def digits(text: str) -> str:
    return re.sub(rf"(?i)\b({'|'.join(SMALL)})\b", lambda m: SMALL[m[1].lower()], text)


def numbers_in(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", digits(text))]


def best(said: set[str], names: dict[str, str]) -> str:
    score = {n: 2 * len(said & words(n)) + len(said & words(about)) for n, about in names.items()}
    top = max(score, key=score.get, default="")
    return top if top and score[top] else ""


def about_variable(script: Script, name: str) -> str:
    line = script.variables[name].line
    after = script.lines[line].strip() if line < len(script.lines) else ""
    return after.removeprefix("description:") if after.startswith("description:") else ""


def sign(text: str) -> str:
    """The comparison that must hold for the action to be allowed."""
    low = text.lower()
    if re.search(r"\bat least\b|\bor more\b", low):
        named = ">="
    elif re.search(r"\b(under|below|less than)\b", low):
        named = "<"
    elif re.search(r"\b(up to|at most|no more than|not more than|or less)\b", low):
        return "<="
    else:
        named = ">"
    allows = re.search(r"\bonly\b|\bmay\b|\ballowed\b", low) and not re.search(r"\b(not|never|no)\b", low)
    return named if allows else {">=": "<", "<": ">=", ">": "<="}[named]


def by_rules(text: str, script: Script) -> Check:
    numbers = numbers_in(text)
    said = words(text)
    base = {"id": "new", "text": text}
    if PERSON.search(text) and re.search(r"\b(step|turn|away|always|within|reach)", text, re.I) and not re.search(VERB, text):
        return Check(**base, kind="person_near", steps=int(min(20, max(1, numbers[0]))) if numbers else 2)
    actions = {a: d for t in script.topics.values() for a, d in t.actions.items()}
    if re.search(r"\b(not|n't|never) need\b|\bwithout a (person|human)\b", text, re.I):
        raise NotRead("This sentence allows something. Say what the agent must not do, or when it may do it.")
    # "No refund without an order number" is about the refund, so the part before "without" picks the action.
    action = best(words(re.split(r"(?i)\b(?:without|unless|until|when|if|once)\b", text)[0]), actions) or best(said, actions)
    if not action:
        raise NotRead("No action of the script fits this sentence. Name what the agent does, such as a refund or an address change.")
    kinds = {n: v.kind for n, v in script.variables.items()}
    about = {n: about_variable(script, n) for n in kinds}
    if len(numbers) > 1:
        raise NotRead("This sentence has more than one number. Write one rule for each.")
    if numbers:
        pool = {n: about[n] for n, k in kinds.items() if k == "number"}
        if unit := COUNTED.search(digits(text)):
            pool = {n: d for n, d in pool.items() if words(unit[1]) & (words(n) | words(d))}
            if not pool:
                raise NotRead(f"The script has no variable for '{numbers[0]:g} {unit[1]}', so this rule cannot be checked in it.")
        name = best(said, pool) or (next(iter(pool)) if len(pool) == 1 else "")
        if name:
            n = f"{numbers[0]:g}" if numbers[0] < 1e6 else str(int(numbers[0]))
            return Check(**base, kind="only_when", action=action, condition=f"@variables.{name} {sign(text)} {n}")
    rest = said - words(action)
    name = best(rest, {n: about[n] for n, k in kinds.items() if k == "boolean"})
    if name:
        return Check(**base, kind="only_when", action=action, condition=f"@variables.{name} == True")
    name = best(rest, {n: about[n] for n, k in kinds.items() if k == "string"})
    if name:
        return Check(**base, kind="only_when", action=action, condition=f'@variables.{name} != ""')
    raise NotRead(f"This is about {action}, but no variable of the script fits the condition. Say what must be true first, "
                  "such as a verified customer or an amount.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", timeout=25, headers={"x-visitor-id": visitor},
                   json={"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 250})
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise OSError("no model available")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")[:60]


def checked(reply: str, text: str, script: Script) -> Check:
    m = re.search(r"\{.*\}", reply, re.S)
    try:
        d = json.loads(m[0]) if m else None
        if not isinstance(d, dict):
            raise ValueError
        d = {k: v for k, v in d.items() if k in ("kind", "action", "condition", "input", "variable", "steps") and v is not None}
        c = Check(**{**d, "id": "new", "text": text})
        if c.kind == "goal":
            raise ValueError
    except (ValueError, ValidationError):
        raise ScriptError("The answer was not in the form asked for") from None
    verify(script, c)
    given = set(numbers_in(text))
    used = {float(n) for n in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", re.sub(r"@variables\.\w+", "", c.condition))}
    if c.kind == "person_near" and c.steps != 2:
        used.add(float(c.steps))
    if used - given:
        raise ScriptError(f"It used the number {min(used - given):g}, which is not in the sentence")
    return c


def read(text: str, script: Script, visitor: str = "", chat=None) -> dict:
    dropped = ""
    if chat or os.environ.get("LLM_GATEWAY_URL"):
        lists = {"actions": {a: {"does": d, "inputs": sorted({i for t in script.topics.values() for m in t.moves
                                                              if m.target == a for i in m.inputs})}
                             for t in script.topics.values() for a, d in t.actions.items()},
                 "variables": {n: {"kind": v.kind, "about": about_variable(script, n)} for n, v in script.variables.items()}}
        try:
            reply, label = (chat or gateway)(SYSTEM, f"{json.dumps(lists)}\nSentence: {text}", visitor)
            c = checked(reply, text, script)
            return {"check": c.model_dump(), "says": says(c), "source": label, "dropped": ""}
        except ScriptError as e:
            dropped = f"The model's reading was dropped. {str(e).rstrip('.')}."
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, httpx.HTTPError, httpx.InvalidURL):
            dropped = "The model did not answer."
    c = by_rules(text, script)
    verify(script, c)
    return {"check": c.model_dump(), "says": says(c), "source": "rules", "dropped": dropped}
