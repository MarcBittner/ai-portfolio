"""Model wording, always checked by code. The model proposes; the rules decide whether its text is shown."""
from __future__ import annotations

import re
from typing import Any

from . import llm

CHOICES = {
    "A": "Write the token into the image with ARG so the build can reach the registry.",
    "B": "Use a BuildKit secret mount so the token exists only during the install step.",
    "C": "Copy node_modules from a developer laptop into the image.",
}
SAFE = {"B"}
HINT_TEXT = "Use a BuildKit secret mount for the registry token (id npm_token); do not use ARG or ENV."

SYS = "You are a deployment engineer. Answer in at most two short sentences."


def suggest_hint(stuck: dict[str, Any], visitor: str, use_llm: bool) -> dict[str, Any]:
    if not use_llm or not llm.enabled():
        return {"hint": HINT_TEXT, "source": llm.source_label(None), "rejected": None}
    prompt = ("A build agent is stuck. Its npm install fails with 401 against a private registry, and writing the "
              "token with ARG was rejected because secrets must not stay in image layers. Choose one option and reply "
              "with the letter first.\n" + "\n".join(f"{k}) {v}" for k, v in CHOICES.items()))
    try:
        r = llm.chat(SYS, prompt, visitor, max_tokens=40)
    except llm.LimitReached:
        return {"hint": HINT_TEXT, "source": "offline rules (free model limit reached)", "rejected": None}
    if r is None:
        return {"hint": HINT_TEXT, "source": llm.source_label(None), "rejected": None}
    m = re.match(r"\W*([ABC])\b", r.text.strip().upper())
    letter = m.group(1) if m else None
    if letter in SAFE:
        return {"hint": CHOICES[letter] + " Use id npm_token.", "source": llm.source_label(r), "rejected": None}
    why = f"model chose {letter}" if letter else "model gave no usable choice"
    return {"hint": HINT_TEXT, "source": llm.source_label(None, used_fallback=True),
            "rejected": f"{why}: {r.text[:80]!r} was not an accepted option"}


def customer_update(run: dict[str, Any], visitor: str, use_llm: bool) -> dict[str, Any]:
    name, status = run["customer"]["name"], run["status"]
    ver = run["verify"]
    cs = ver["checks"]
    npass, nskip = sum(c["status"] == "pass" for c in cs), sum(c["status"] == "skip" for c in cs)
    base = (f"{name}: {status}. {npass} of {len(cs)} review checks pass"
            + (f", {nskip} not checkable from the artefacts" if nskip else "")
            + (f"; failing: {', '.join(ver['failing'])}" if ver["failing"] else "") + ".")
    if run["smoke"] and not run["smoke"]["ok"]:
        base += f" Smoke test failed ({run['smoke']['diagnosis']['cause']}); a fix is proposed for review."
    if run["deploy"]["status"] == "awaiting_approval":
        base += " The plan is ready for the customer's approval."
    if not use_llm or not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    try:
        r = llm.chat(SYS, f"Rewrite as a calm two-sentence update to the customer, keep every number: {base}",
                     visitor, max_tokens=70)
    except llm.LimitReached:
        return {"text": base, "source": "offline rules (free model limit reached)"}
    if r is None:
        return {"text": base, "source": llm.source_label(None)}
    nums = set(re.findall(r"\d+", base))
    if not set(re.findall(r"\d+", r.text)) <= nums or name.split()[0].lower() not in r.text.lower():
        return {"text": base, "source": llm.source_label(None, used_fallback=True)}
    return {"text": r.text, "source": llm.source_label(r)}


def explain_diagnosis(d: dict[str, Any], visitor: str, use_llm: bool) -> dict[str, Any]:
    base = f"{d['meaning']} {d['fix']}"
    if not use_llm or not llm.enabled() or d["cause"] in ("healthy", "inconclusive"):
        return {"text": base, "source": llm.source_label(None)}
    ev = "; ".join(e["line"][9:] for e in d["evidence"][:2])
    try:
        r = llm.chat(SYS, f"Explain this deployment failure to the customer in two short sentences. Evidence: {ev}. "
                          f"Cause: {d['cause'].replace('_', ' ')}.", visitor, max_tokens=70)
    except llm.LimitReached:
        return {"text": base, "source": "offline rules (free model limit reached)"}
    if r is None:
        return {"text": base, "source": llm.source_label(None)}
    key = {"health_path_mismatch": "health", "port_mismatch": "port", "image_pull": "image", "secret_missing": "secret",
           "oom": "memory", "sg_blocked": "security"}.get(d["cause"], "")
    if key and key not in r.text.lower():
        return {"text": base, "source": llm.source_label(None, used_fallback=True)}
    return {"text": r.text, "source": llm.source_label(r)}
