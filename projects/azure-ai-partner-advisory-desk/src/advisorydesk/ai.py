"""The model writes; code checks what it wrote before anyone sees it."""
import json
import os
import re
import urllib.request

EXPLAIN = {
    "owner": "Write to a business owner with no technical background. No product jargon.",
    "architect": "Write to a solution architect. Name the services.",
}
RULES = ("Use only the facts given. Copy numbers exactly and add none. State the verdict in its exact words. "
         "Under 90 words.")
ANSWER = ("Answer a Microsoft partner's question using only the notes. "
          "End each sentence with its note number in square brackets, like [3]. Add no numbers or prices. "
          "If the notes do not answer it, say a specialist is needed. Under 90 words.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "azure-ai-partner-advisory-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".").removesuffix(".00") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def explain_problem(text: str, facts: str, verdict: str) -> str:
    extra = numbers(text) - numbers(facts)
    if extra:
        return f"Model draft used a number that is not in the assessment: {', '.join(sorted(extra))}"
    if verdict.lower() not in text.lower():
        return f"Model draft did not state the verdict \u201c{verdict}\u201d"
    return ""


def answer_problem(text: str, notes: list[dict]) -> str:
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    if not cited:
        return "Model draft cited no note"
    if not cited <= {n["id"] for n in notes}:
        return "Model draft cited a note it was not given"
    extra = numbers(re.sub(r"\[\d+\]", "", text)) - numbers(" ".join(n["text"] for n in notes))
    if extra:
        return f"Model draft added a number: {', '.join(sorted(extra))}"
    return ""


def _draft(system: str, prompt: str, check, fallback: str, visitor: str, chat) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(system, prompt, visitor)
            reason = check(text)
            if not reason:
                return {"text": text, "source": label, "model": True, "checked": "Passed the checks"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": fallback, "source": "Written from the figures, no model", "model": False, "checked": reason}


def explain(audience: str, facts: str, verdict: str, fallback: str, visitor: str = "", chat=gateway) -> dict:
    return _draft(f"{EXPLAIN[audience]} {RULES}", facts, lambda t: explain_problem(t, facts, verdict),
                  fallback, visitor, chat)


def answer(question: str, notes: list[dict], visitor: str = "", chat=gateway) -> dict:
    listed = "\n".join(f"[{n['id']}] {n['title']}: {n['text']}" for n in notes)
    prompt = f"Notes:\n{listed}\n\nQuestion: {question}"
    fallback = " ".join(f"{n['text']} [{n['id']}]" for n in notes[:2])
    return _draft(ANSWER, prompt, lambda t: answer_problem(t, notes), fallback, visitor, chat)
