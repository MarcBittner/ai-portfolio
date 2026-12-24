"""The two jobs a language model gets: reading a free-text note and wording a client brief. Code checks both."""
import http.client
import json
import os
import re
import urllib.request

from . import rules

RULES = "Rules (no model)"
NOTE_KINDS = {"preapplication", "site_survey", "other"}
NOTE_SYSTEM = ('Classify the public note. Reply with JSON only: {"kind": "preapplication" | "site_survey" | "other", '
               '"quote": "<words copied exactly from the note that show it>"}. '
               "preapplication means someone asked the city about putting up a new building.")
BRIEF_SYSTEM = ("Write a short note to an architecture practice about a possible project. Use only the facts given. "
                "Keep the address and the score written as 'N out of 100'. Put each record number in square brackets "
                "after its fact. Say what is possible, never what will happen. Do not mention owners' private lives. "
                "If the facts say that internal records count, copy that sentence word for word. Under 120 words.")
INTERNAL = "The score also counts records that we keep internal and do not list here."
NOTE_SECONDS, BRIEF_SECONDS = 10, 20
PRIVATE = re.compile(r"(?:divorc|probate|dissolution|marriage|deceased|\bdeath\b|\bdied\b|bankrupt|\bseparated\b|separation|widow"
                     r"|\bheirs?\b|inherit|family court|estate (sale|of))\w*", re.IGNORECASE)
NOT_YET = r"(?<!not )(?<!nothing is )(?<!not yet )(?<!isn't )"
CERTAIN = re.compile(r"\b(will|going to) (be )?(built|build|happen|proceed)\b|\bis (being )?buil|guarantee|\bdefinitely\b"
                     rf"|\b{NOT_YET}(confirmed|certain|certainly)\b", re.IGNORECASE)
ADDRESS = re.compile(r"\b\d+[A-Z]? (?:[A-Z][a-z]+ )+(?:Street|St|Road|Rd|Row|Court|Ct|Lane|Way|Avenue|Ave|Drive|Place)\b")


def gateway(system: str, prompt: str, visitor: str, seconds: int = BRIEF_SECONDS) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 300}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "signal-chain-demo"})
    with urllib.request.urlopen(req, timeout=seconds) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "Language model"


def _ask(chat, *request) -> tuple[str, str] | None:
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return None
    try:
        return chat(*request)
    except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None


def rule_kind(note: str) -> str:
    low = note.lower()
    if re.search(r"(storey|story|new (\w+ )?building|pre-application)", low):
        return "preapplication"
    return "site_survey" if re.search(r"boring|soil|survey", low) else "other"


def read_note(note: str, visitor: str = "", chat=gateway) -> dict:
    answer = _ask(chat, NOTE_SYSTEM, note, visitor, NOTE_SECONDS)
    why = "Model unavailable"
    if answer:
        text, label = answer
        try:
            got = json.loads(text[text.index("{"): text.rindex("}") + 1])
            kind, quote = got["kind"], str(got["quote"]).strip()
            if kind not in NOTE_KINDS:
                why = "Model named a kind that a note cannot carry"
            elif len(quote) < 8 or quote.lower() not in note.lower():
                why = "Model quoted words that are not in the note"
            else:
                return {"kind": kind, "quote": quote, "source": label, "why_not_model": ""}
        except (ValueError, KeyError, TypeError):
            why = "Model reply could not be read"
    return {"kind": rule_kind(note), "quote": "", "source": RULES, "why_not_model": why}


def brief_problems(text: str, score: int, citable: set[str], parcels: dict[str, list[str]],
                   internal: bool = False) -> list[str]:
    found = []
    if m := PRIVATE.search(text):
        found.append(f"Mentions a private event in an owner's life (“{m.group(0)}”)")
    if m := CERTAIN.search(text):
        found.append(f"Sounds certain (“{m.group(0)}”). A score is not a fact")
    stated = re.findall(r"(\d+)\s*(?:%|out of 100|/ ?100)", text)
    if not stated:
        found.append(f"Does not state the score, {score} out of 100")
    if any(int(n) != score for n in stated + re.findall(r"\bscor\w+(?: (?:of|is|at))? (\d+)", text, re.IGNORECASE)):
        found.append(f"States a different score from {score}")
    if internal and "internal" not in text.lower():
        found.append("Does not say that the score also counts internal records")
    cited = {c.upper() for c in re.findall(r"\bR\d+\b", text, re.IGNORECASE)}
    if not cited:
        found.append("The text cites no record")
    if bad := sorted(cited - citable):
        found.append(f"Cites {', '.join(bad)}, which is not a public record that counts")
    for address in ADDRESS.findall(text):
        if rules.resolve(address, parcels) is None:
            found.append(f"Names another address: {address}")
    return found


def write_brief(prompt: str, template: str, *, score: int, citable: set[str], parcels: dict, internal: bool = False,
                visitor: str = "", chat=gateway) -> dict:
    answer = _ask(chat, BRIEF_SYSTEM, prompt, visitor)
    why = "Model unavailable"
    if answer:
        text, label = answer
        problems = brief_problems(text, score, citable, parcels, internal)
        if not problems:
            return {"text": text, "source": label, "why_not_model": ""}
        why = "Model draft rejected: " + "; ".join(problems)
    return {"text": template, "source": RULES, "why_not_model": why}
