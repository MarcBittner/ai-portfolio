"""The sit-down sentence. A model may word it; code checks it; the rule sentence is the fallback."""
import json
import os
import re
import urllib.request
from http.client import HTTPException

SYSTEM = ("Reword this note from an engineering manager as one kind, plain sentence that offers help to a team. "
          "Keep the case number. Name no person, judge nobody, add no fact.")
BLAME = re.compile(r"\b(slow|fault|blame|poor|underperform\w*|careless|fail(?:ed|ing)? you|engineer)\b", re.IGNORECASE)


def gateway(note: str) -> str:
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": note}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "user-agent": "three-team-release-check"})
    with urllib.request.urlopen(request, timeout=8) as reply:
        body = json.load(reply)
    if body.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return body["choices"][0]["message"]["content"]


def acceptable(text: str, case: int) -> bool:
    numbers = set(re.findall(r"\d+", text))
    return (0 < len(text) <= 300 and "\n" not in text and f"case {case}" in text.lower()
            and numbers == {str(case)} and not BLAME.search(text))


def say(note: str, case: int, chat=gateway) -> tuple[str, str]:
    """Returns the sentence and who wrote it."""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return note, "rule"
    try:
        text = str(chat(note)).strip()
    except (OSError, RuntimeError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        return note, "rule, the model did not answer"
    if not acceptable(text, case):
        return note, "rule, the model's sentence failed the check"
    return text, "model"
