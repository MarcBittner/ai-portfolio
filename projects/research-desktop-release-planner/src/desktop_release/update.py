"""The note to non-technical stakeholders. Code writes the facts and a template;
a model may reword it, and the rewording is used only if it adds no number."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You write a short update for non-technical managers about a planned software release. "
          "Plain English, under 110 words, no jargon, no headings, no lists. Use only the facts given. "
          "Keep every number as written and add none. Say plainly if the plan is not safe.")


def said(clock: str) -> str:
    h = int(clock[:2])
    return f"{clock} ({h % 12 or 12} {'am' if h < 12 else 'pm'})"


def facts(roll: dict, work: dict) -> list[str]:
    s = roll["summary"]
    out = [f"Verdict: {s['verdict']}.",
           f"The maintenance window runs from {said(s['start'])} to {said(s['end'])}.",
           f"{s['hosts_done']} of {s['hosts_total']} servers are updated in this window.",
           f"Running sessions cut off: {s['dropped']}.",
           f"New sessions turned away: {s['refused']}."]
    if s["version_faults"]:
        out.append("The planned order upgrades the on-premises part before the cloud part, which stops new sessions.")
    for d in roll["deferred"]:
        out.append(f"Server {d['host']} waits for a later window: {d['why']}.")
    if work["slipped"]:
        out.append("Not in this release: " + "; ".join(t["title"] for t in work["slipped"]) + ".")
    else:
        out.append("All planned work fits in this release.")
    return out


def template(lines: list[str]) -> str:
    return " ".join(lines)


def numbers(text: str) -> set[str]:
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", text)}


def check(text: str, lines: list[str]) -> str:
    """Why the model's text is refused, or "" when it may be shown."""
    if not text or len(text) > 1200:
        return "empty or too long"
    extra = numbers(text) - numbers(" ".join(lines))
    if extra:
        return f"it used a number that is not in the facts: {', '.join(sorted(extra))}"
    verdict = lines[0]
    if "not safe" in verdict and not re.search(r"not (yet )?(safe|ready)|unsafe|should not|must not", text, re.I):
        return "it did not say the plan is unsafe"
    return ""


def ask_model(prompt: str, visitor: str) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return "", "no model configured"
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 260}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read())
        # The small backup model has turned "not in this release" into a promise.
        if d.get("x_tier") in ("offline", "fallback"):
            return "", "only the small backup model answered, and its wording is not used"
        text = d["choices"][0]["message"]["content"].strip().replace("**", "")
        return text, d.get("x_label") or d.get("model") or "model"
    except urllib.error.HTTPError as e:
        return "", "model rate limit reached" if e.code == 429 else f"model gateway HTTP {e.code}"
    except (OSError, KeyError, ValueError, IndexError, AttributeError):
        return "", "model gateway unreachable"


def write(roll: dict, work: dict, visitor: str = "") -> dict:
    lines = facts(roll, work)
    text, label = ask_model("Facts:\n" + "\n".join(lines), visitor)
    if text:
        why = check(text, lines)
        if not why:
            return {"text": text, "source": f"Worded by {label}; numbers checked against the plan.", "facts": lines}
        label = f"model wording refused because {why}"
    return {"text": template(lines), "source": f"Written from a fixed template ({label}).", "facts": lines}
