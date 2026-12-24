"""Writes the short messages of the week. A model may word them; code decides whether its text is used."""

import http.client
import json
import os
import re
import urllib.request
from collections.abc import Callable

MAX_WORDS = 110
GAP = re.compile(r"\{(\w+)\}")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
SYSTEM = (
    "You write short, warm, plain messages for the person who runs the ambassador network of a company that is "
    "introducing an AI assistant. Write only the message, no subject line. Keep each gap in curly brackets "
    "exactly as given, such as {person}; do not add other gaps. Do not add facts, numbers, dates or promises. "
    f"Under {MAX_WORDS - 20} words."
)

KINDS: dict[str, tuple[str, str]] = {
    "approval": (
        (
            "Ask the manager of {person} in {team} to approve them as an ambassador for {hours_a_week} a week. "
            "The answer is needed by {by}."
        ),
        (
            "Hello,\n\n{person} would like to be an ambassador for {team}: a colleague who helps others use the new AI "
            "assistant. It takes {hours_a_week} a week until {until}, beside the normal job.\n\nWould you approve this by "
            "{by}? If it does not fit right now, please say so and I will ask someone else.\n\nThank you"
        ),
    ),
    "call": (
        (
            "Check in with the ambassador {person} in {team}, who has not logged any hours for two weeks. Ask openly "
            "whether they still have time for {hours_a_week} a week. A no is fine. An answer is needed by {by}."
        ),
        (
            "Hi {person},\n\nI have not seen any ambassador hours from you for two weeks, so I wanted to ask how things "
            "are in {team}. Do you still have room for {hours_a_week} a week until {until}?\n\nIf not, that is fine. Just "
            "tell me by {by} so I can find someone else.\n\nThank you"
        ),
    ),
    "signOff": (
        "Ask the lead of {team} to sign off the launch message by {by}. {sign_reason} It goes out on {send}.",
        (
            "Hello,\n\n{sign_reason} Could you read the launch message for {team} and sign it off by {by}? It goes out on "
            "{send}. Without your yes, {team} gets it later.\n\nThank you"
        ),
    ),
    "question": (
        (
            "Ask the technical lead for an answer that everybody can understand to this question from {team}: {question} "
            "It is needed by {by}, before the launch message goes out."
        ),
        (
            'Hello,\n\npeople in {team} are asking: "{question}"\n\nCould you give me an answer in one or two plain '
            "sentences by {by}? I will send it to the ambassadors before the launch message goes out on {send}.\n\n"
            "Thank you"
        ),
    ),
    "borrow": (
        (
            "Ask the leads of {lender} and {team} to let the ambassador {person} from {lender} run sessions in {team} "
            "until {until}, within the {hours_a_week} a week already agreed. An answer is needed by {by}."
        ),
        (
            "Hello,\n\n{team} is short of ambassadors and {lender} can spare one. May {person} run sessions "
            "in {team} until {until}? It stays within the {hours_a_week} a week you agreed to.\n\nPlease let me know by "
            "{by}.\n\nThank you"
        ),
    ),
    "catchUp": (
        (
            "Invite {people} from {team} to one two hour session on peer coaching and train the trainer, by {by}, so that "
            "they can start with their teams after the launch message on {send}."
        ),
        (
            "Hello {people},\n\nthere is one more step before you start with your teams: a two hour session on peer "
            "coaching and train the trainer. I will hold it no later than {by}, before the launch message goes out on {send}."
            "\n\nCan you make it?\n\nThank you"
        ),
    ),
    "held": (
        (
            "Tell the lead of {team} that their launch message does not go out on {send} but with a later one, and why: "
            "{reason} Say that you will be in touch about the next step."
        ),
        (
            "Hello,\n\nthe launch message for {team} will not go out on {send}. The reason: {reason}\n\nI would rather "
            "send it later than have people ask for help that is not there yet. I will come back to you about the next "
            "step.\n\nThank you"
        ),
    ),
}
NEEDED = {
    "approval": {"person", "team"},
    "call": {"person"},
    "signOff": {"team"},
    "question": {"question"},
    "borrow": {"person", "team", "lender"},
    "catchUp": {"people"},
    "held": {"team", "reason"},
}


def gateway(system: str, prompt: str) -> str:
    headers = {"content-type": "application/json", "user-agent": "ambassador-week-planner"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 350}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "20"))) as r:
        answer = json.load(r)
    if answer.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return answer["choices"][0]["message"]["content"].strip()


def fault(kind: str, text: str, facts: dict[str, str]) -> str | None:
    """Why a text by the model may not be used, or None."""
    allowed = set(GAP.findall(KINDS[kind][0])) - facts.keys()
    gaps = set(GAP.findall(text))
    if missing := NEEDED[kind] - gaps:
        return f"it left out {', '.join(sorted(missing))}"
    if gaps - allowed or re.search(r"\[[^\]]*\]|[{}]", GAP.sub("", text)):
        return "it left a gap nobody can fill"
    due = facts["send"] if kind == "held" else facts["by"]
    if due not in text:
        return "it left out the date"
    if kind in ("approval", "call") and facts["hours_a_week"] not in text:
        return "it left out the hours a week"
    known = {n for v in facts.values() for n in NUMBER.findall(v)}
    if extra := [n for n in NUMBER.findall(text) if n not in known]:
        return f"it added the number {extra[0]}"
    if len(text.split()) > MAX_WORDS:
        return "it is too long"
    return None


def write(
    kind: str,
    hours: float | None,
    changed: bool,
    by: str,
    send: str,
    until: str,
    chat: Callable[[str, str], str] = gateway,
) -> dict[str, str]:
    facts = {
        "by": by,
        "send": send,
        "until": until,
        "hours_a_week": f"{hours:g} hours" if hours else "some hours",
        "sign_reason": "The wording was changed after your sign-off, so I have to ask again."
        if changed
        else "Your sign-off is still open.",
    }

    def fill(text: str) -> str:
        return GAP.sub(lambda m: facts.get(m[1], m[0]), text)

    goal, template = map(fill, KINDS[kind])
    plain = {"text": template, "source": "template"}
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return plain | {"note": "Standard text. No language model is connected."}
    try:
        text = chat(SYSTEM, goal)
        if not isinstance(text, str):
            raise TypeError("no text")
    except (OSError, http.client.HTTPException, RuntimeError, LookupError, ValueError, TypeError, AttributeError):
        return plain | {"note": "Standard text. The language model did not answer."}
    if why := fault(kind, text, facts):
        return plain | {"note": f"Standard text. The language model wrote one too, but {why}."}
    return {
        "text": text,
        "source": "model",
        "note": "Written by a language model. Code checked the names, the date and the numbers in it.",
    }
