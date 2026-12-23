"""Executive brief drafting. The model writes it; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write a short note from a software seller to a customer executive. Write as the seller, using we and your. "
          "The seller proposes; the customer has proposed nothing. Use only the facts given. "
          "Name the company and write the annual estimate exactly as given, and call it an estimate. "
          "State the proof test. No other money amounts, no percentages that were not given, no promises, "
          "no product or vendor names. End by asking for a 30 minute meeting. No sign-off or signature. Under 90 words.")


def unsigned(text: str) -> str:
    """Small models add a placeholder signature even when told not to."""
    return re.split(r"\n\s*(?:best(?: regards)?|kind regards|regards|sincerely|thank you),?\s*\n", text, flags=re.IGNORECASE)[0].strip()


def problem(text: str, company: str, amount: str, facts: str) -> str:
    low = text.lower()
    if "your" not in low or re.search(rf"{re.escape(company.lower())} (proposes|has proposed|offers)", low):
        return "Model draft did not read as a note from the seller to the customer"
    if "[" in text:
        return "Model draft left a placeholder in the text"
    if company.lower() not in low:
        return "Model draft did not name the company"
    if amount not in text:
        return f"Model draft left out the {amount} estimate"
    if "estimat" not in low:
        return "Model draft stated the figure as a fact, not an estimate"
    if any(m.rstrip(".,") != amount for m in re.findall(r"\$\d[\d,.]*(?:\s?(?:k|m|million|billion)\b)?", text)):
        return "Model draft added a money amount we did not give it"
    if any(p not in facts for p in re.findall(r"\d+(?:\.\d+)?%", text)):
        return "Model draft added a percentage we did not give it"
    if re.search(r"\bguarantee|\bwill (save|cut|reduce|increase)\b", low):
        return "Model draft promised a result"
    if "meet" not in low and "30 minute" not in low and "30-minute" not in low:
        return "Model draft did not ask for a meeting"
    return ""


def template(first: str, company: str, play: str, point: str, amount: str, proof: str) -> str:
    return (f"{first},\n\nFor {company} I suggest one focused step: {play[0].lower() + play[1:]}. {point}\n\n"
            f"Our planning estimate for running it is {amount} a year. Before you commit to that, "
            f"we agree the proof test: {proof}\n\nCould we take 30 minutes to check the estimate against your volumes?")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "ai-workload-territory-planner"})
    with urllib.request.urlopen(req, timeout=80) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def executive_brief(first: str, company: str, play: str, point: str, amount: str, proof: str, visitor: str = "",
                    chat=gateway) -> dict:
    facts = (f"Reader first name: {first}\nCompany: {company}\nProposal: {play}\nWhy it matters: {point}\n"
             f"Annual estimate: {amount}\nProof test: {proof}")
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, facts, visitor)
            text = unsigned(text)
            reason = problem(text, company, amount, facts)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Company named, figure matches the calculator, no added amounts or promises"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(first, company, play, point, amount, proof), "source": "Standard template (no model)",
            "checked": reason}
