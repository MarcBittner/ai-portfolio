"""The retest note for the client. A model may write it; code checks its numbers and verdicts, else fixed text is used."""
import os
import re

import httpx

SAYS = {"open": "stays open", "closed": "can be closed", "unclear": "is not settled"}
SYSTEM = ("You write the retest note of a security review for a client's engineering lead. Plain words, short sentences, at most 170 words. "
          "Use only the facts given. Copy each number exactly as written and add no other number. "
          "Use the two verdict phrases exactly as given, each once. Do not soften a verdict.")


def percent(v: float | None) -> str:
    return "nothing" if v is None else f"{100 * v:.1f}".removesuffix(".0") + "%"


def facts(r: dict) -> list[str]:
    t, k, f = r["theft"], r["leak"], r["fix"]
    shown = {"full": "the full score", "2": "the score with 2 decimals", "1": "the score with 1 decimal", "label": "only yes or no"}[f["detail"]]
    return [
        f"Setting tested: the endpoint returns {shown}, {f['per_day']:,} calls a day per key, {f['keys']:,} key(s) per party, {f['days']:,} day(s) until noticed"
        + (", model retrained carefully." if f["careful"] else "."),
        f"F-1 {SAYS[t['verdict']]}. Copying the model through the endpoint. "
        f"The first script got the model's answer for {percent(t['before'])} of people before the fix and gets {percent(t['script'])} now. "
        f"An attacker who adapts gets {percent(t['best'])} of the answers with {t['questions']:,} questions. The agreed bar is {r['bar']['theft']}%.",
        f"F-2 {SAYS[k['verdict']]}. Telling who was in the training data. "
        f"The first script had an AUC of {k['before']:.2f} before the fix and " + (f"has {k['script']:.2f} now. " if k["script"] is not None else "gets nothing now. ")
        + f"An attacker who adapts has an AUC of {k['best']:.2f}, plus or minus {k['margin']:.2f}. The agreed bar is {r['bar']['leak'] / 100:.2f}, and 0.50 is a coin toss.",
        f"Next for F-1: {r['advice']['theft']}",
        f"Next for F-2: {r['advice']['leak']}",
    ]


def numbers(text: str) -> set[str]:
    # F-1 and F-2 are names; a leading list number at the start of a line is layout
    text = re.sub(r"\bF-[12]\b|^\s*\d+[.)]\s", " ", text, flags=re.M)
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problem(text: str, r: dict) -> str:
    """Why a model's note may not be shown, or nothing."""
    made_up = numbers(text) - numbers("\n".join(facts(r)))
    if made_up:
        return f"it held a number that was not measured ({sorted(made_up)[0]})"
    low = re.sub(r"[*_`]", "", text).lower()
    for name, part in (("f-1", "theft"), ("f-2", "leak")):
        right = SAYS[r[part]["verdict"]]
        if f"{name} {right}" not in low:
            return f"it did not state that {name.upper()} {right}"
        if any(f"{name} {other}" in low for other in SAYS.values() if other != right):
            return f"it gave {name.upper()} two verdicts"
    return ""


def gateway(prompt: str) -> str:
    key = os.environ.get("LLM_API_KEY")
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", timeout=25,
                   headers={"authorization": f"Bearer {key}"} if key else {},
                   json={"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 500,
                         "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]})
    r.raise_for_status()
    text = r.json()["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty answer")
    return text.strip()


def write(r: dict, ask=gateway) -> dict:
    lines = facts(r)
    plain = "\n\n".join(["Retest note", *lines])
    if ask is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": plain, "by": "rules", "why": "No model is connected, so this is fixed text filled with the measured numbers."}
    try:
        text = ask("\n".join(lines))
    except (httpx.HTTPError, httpx.InvalidURL, KeyError, IndexError, TypeError, ValueError):
        return {"text": plain, "by": "rules", "why": "The model did not answer, so this is fixed text filled with the measured numbers."}
    bad = problem(text, r)
    if bad:
        return {"text": plain, "by": "rules", "why": f"The model's note was thrown away: {bad}. This is fixed text filled with the measured numbers."}
    return {"text": text, "by": "model", "why": "Written by a language model. Its numbers and both verdicts were checked against the measurement. Read the rest yourself."}
