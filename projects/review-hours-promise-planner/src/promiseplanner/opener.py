"""Words for opening a one-on-one. The numbers come from the browser's rules; a model may phrase them, code checks it."""
import json
import os
import re
import urllib.request

FIELDS = {
    "fast-read": ("reviews", "lines", "minutes", "escaped"),
    "carries": ("share", "reviews", "minutes"),
    "missing-evidence": ("changes", "pieces"),
    "no-reviews": ("reviews", "changes"),
}
MAX_WORDS = 80
VERDICTS = re.compile(
    r"\b(careless\w*|lazy|laziness|sloppy|negligen\w*|unacceptable|underperform\w*|poor|bad|fault|blame\w*|fail(ed|ing|ure)?|"
    r"warning|disappoint\w*|rubber[- ]?stamp\w*|must|should have)\b", re.IGNORECASE)
SYSTEM = (
    "You help an engineering manager open one topic in a one-on-one. Write at most three short sentences to the engineer. "
    "Start with their name. State the numbers given, in digits, and no other number. Say there may be a good reason. "
    "End with one open question. Do not judge, praise, instruct or name anyone else."
)


def _s(n: int) -> str:
    return "" if n == 1 else "s"


def facts(kind: str, v: dict[str, int]) -> str:
    if kind == "fast-read":
        bug = f" {v['escaped']} of them let a bug through." if v["escaped"] else ""
        return f"{v['reviews']} of last week's reviews covered {v['lines']} lines in {v['minutes']} minutes.{bug}"
    if kind == "carries":
        return f"last week {v['share']}% of the team's review time was yours, {v['minutes']} minutes over {v['reviews']} reviews."
    if kind == "missing-evidence":
        return f"{v['changes']} open change{_s(v['changes'])} came to review with {v['pieces']} pieces of evidence still missing."
    return f"you have {v['changes']} change{_s(v['changes'])} open and did {v['reviews']} reviews last week."


ASK = {
    "fast-read": "There may be a good reason. What did you check yourself, and what did you leave to the tests?",
    "carries": "That may be your choice. Which of them could someone else have done, and what would they need to know first?",
    "missing-evidence": "There may be a good reason. How do you decide the agent's work is ready for someone else to read?",
    "no-reviews": "Maybe nobody asked. Which part of the system would you like to be able to approve next?",
}


def by_rules(name: str, kind: str, values: dict[str, int]) -> str:
    return f"{name}, {facts(kind, values)} {ASK[kind]}"


def problem(text: str, name: str, values: dict[str, int]) -> str:
    if len(text.split()) > MAX_WORDS:
        return "was too long"
    if name.lower() not in text.lower():
        return f"did not speak to {name}"
    rest = re.sub(re.escape(name), "", text, flags=re.IGNORECASE)
    numbers = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", rest)}
    numbers = {n.rstrip(".") for n in numbers}
    invented = sorted(numbers - {str(v) for v in values.values()})
    if invented:
        return f"used a number that is not in the data ({invented[0]})"
    if not numbers:
        return "left out every number"
    if verdict := VERDICTS.search(rest):
        return f'passed a verdict ("{verdict.group(0)}")'
    if not text.rstrip().endswith("?"):
        return "did not end with a question"
    return ""


def gateway(prompt: str) -> str:
    body: dict = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 200}
    if model := os.environ.get("LLM_MODEL"):
        body["model"] = model
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "user-agent": "review-hours-promise-planner"})
    with urllib.request.urlopen(request, timeout=20) as response:
        reply = json.load(response)
    if reply.get("x_tier") == "offline":
        raise ValueError("no model available")
    return reply["choices"][0]["message"]["content"].strip()


def write(name: str, kind: str, values: dict[str, int], allowed: bool) -> dict[str, str]:
    if not os.environ.get("LLM_GATEWAY_URL"):
        note = "Written by rules: no model is connected."
    elif not allowed:
        note = "Written by rules: the hourly limit for model drafts is reached."
    else:
        try:
            text = gateway(f"Engineer: {name}\nData: {facts(kind, values)}")
            reason = problem(text, name, values)
            if not reason:
                return {"text": text, "source": "model", "note": "Written by a language model. Code checked its numbers and tone."}
            note = f"Written by rules: the model's draft {reason}."
        except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError):
            note = "Written by rules: the model did not answer."
    return {"text": by_rules(name, kind, values), "source": "rules", "note": note}
