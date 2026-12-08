"""One Socratic question per mistake. The model writes it; code decides if it may be shown."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

SYSTEM = ("You are a patient maths tutor. Reply with ONE short guiding question, at most 35 words, "
          "about the student's mistake. Never write the corrected line and never state the final answer.")

TEMPLATES = {
    "partial_distribution": "When you multiply a number into a bracket, how many terms inside the bracket does it have to reach?",
    "move_no_flip": "When a term crosses the equals sign, what happens to its sign, and which operation on both sides would make it disappear?",
    "partial_division": "If you divide one side by a number, what must happen to every term on the other side?",
    "one_sided": "Compare the two sides of your new line with the line before: what did you change on one side, and did the other side change the same way?",
    "arithmetic": "Check that line again with a smaller step: which single calculation could you redo to confirm it?",
    "unreadable": "Could you rewrite that line as one equation with a single = sign?",
}


def prompt_for(problem: str, prev: str, line: str, desc: str) -> str:
    return f"Equation: {problem}\nLine before: {prev}\nStudent's line: {line}\nMistake: the student {desc}."


def check_hint(text: str, solution: str | None) -> str | None:
    """Return the reason a model hint must not be shown, or None if it is fine."""
    t = text.strip()
    if not t:
        return "empty"
    if "?" not in t:
        return "not a question"
    if len(t) > 320 or len(re.findall(r"[.!?]", t)) > 4:
        return "too long"
    if solution is not None:
        sol = re.escape(solution)
        if re.search(rf"x\s*=\s*{sol}(?![\d/])", t) or re.search(rf"(answer|solution)[^.?]*\b{sol}\b", t, re.I):
            return "gives the answer away"
    if re.search(r"\b(the correct (line|step)|should be|the answer is)\b", t, re.I):
        return "gives the correction away"
    return None


def gateway_hint(prompt: str, visitor: str) -> tuple[str, str, str] | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    body = json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": 60}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
            tier = d.get("x_tier", "unknown")
            if tier == "offline":
                return None
            return d["choices"][0]["message"]["content"].strip(), tier, d.get("x_label", "")
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 2:
                return None
            time.sleep(8)
        except (urllib.error.URLError, TimeoutError, ValueError, OSError, KeyError, IndexError):
            return None
    return None


def make_hint(problem: str, prev: str, line: str, misconception: str, desc: str,
              solution: str | None, visitor: str, use_model: bool, complete=gateway_hint) -> dict:
    template = TEMPLATES.get(misconception, TEMPLATES["arithmetic"])
    if not use_model:
        return {"text": template, "source": "template", "tier": "", "label": "", "note": "model switched off"}
    got = complete(prompt_for(problem, prev, line, desc), visitor)
    if got is None:
        return {"text": template, "source": "template", "tier": "", "label": "",
                "note": "no model answered; showing the built-in question"}
    text, tier, label = got
    why = check_hint(text, solution)
    if why:
        return {"text": template, "source": "template", "tier": tier, "label": label,
                "note": f"model reply rejected by the checker ({why}); showing the built-in question",
                "rejected": text}
    return {"text": text, "source": "model", "tier": tier, "label": label, "note": ""}
