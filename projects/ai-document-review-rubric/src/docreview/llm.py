"""Reviewer-feedback narration through the shared gateway.

Code decides what is wrong (the findings); the model only phrases the feedback.
Its answer is accepted only if every finding id it cites exists, otherwise the
templated feedback is shown and the page says why.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You review engineering documents. Write at most two sentences of actionable "
          "feedback using only the numbered findings. Cite each finding you use as [F1].")


def template(findings: list[dict]) -> str:
    if not findings:
        return "No rubric issues found. The document can be accepted as written."
    top = sorted(findings, key=lambda f: f["severity"] != "major")[:3]
    return " ".join(f"[{f['id']}] {f['message']} {f['fix']}" for f in top)


def validate(answer: str, findings: list[dict]) -> tuple[bool, str]:
    ids = set(re.findall(r"\[(F\d+)\]", answer))
    known = {f["id"] for f in findings}
    if not ids:
        return False, "the model cited no finding"
    if ids - known:
        return False, "the model cited findings that do not exist"
    return True, ""


def _call(prompt: str, visitor: str) -> dict:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 90}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=85) as r:
        return json.loads(r.read())


def feedback(findings: list[dict], visitor: str = "") -> dict:
    base = {"template": template(findings)}
    if not findings:
        return {**base, "source": "template", "text": base["template"], "tier": None,
                "note": "Nothing to narrate."}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**base, "source": "template", "text": base["template"], "tier": None,
                "note": "No gateway configured; showing the templated feedback."}
    prompt = "\n".join(f"[{f['id']}] ({f['dimension']}) {f['message']}" for f in findings[:5])
    try:
        d = _call(prompt, visitor)
    except urllib.error.HTTPError as e:
        why = "daily limit reached" if e.code == 429 else f"gateway error {e.code}"
        return {**base, "source": "template", "text": base["template"], "tier": None,
                "note": f"{why}; showing the templated feedback."}
    except Exception as e:  # network, timeout, bad JSON
        return {**base, "source": "template", "text": base["template"], "tier": None,
                "note": f"gateway unreachable ({type(e).__name__}); showing the templated feedback."}
    answer = d["choices"][0]["message"]["content"].strip()
    tier, label = d.get("x_tier"), d.get("x_label")
    ok, why = validate(answer, findings)
    if ok:
        return {**base, "source": "model", "text": answer, "tier": tier, "label": label,
                "note": f"Phrased by the {tier} tier; finding ids checked."}
    return {**base, "source": "template", "text": base["template"], "tier": tier, "label": label,
            "rejected": answer[:200],
            "note": f"The {tier} tier answered but {why}; showing the templated feedback."}
