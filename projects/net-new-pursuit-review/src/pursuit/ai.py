import json
import os
import urllib.request

SYSTEM = ("You coach a pre-sales systems engineer before a customer meeting. Write at most 120 words: one short "
          "opening line, then one discovery question for each gap listed, each on its own line starting with the "
          "gap name and a colon. Use only the facts given. Do not invent numbers or name vendors.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 260}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "net-new-pursuit-review"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def problem(text: str, gaps: list[str]) -> str:
    low = text.lower()
    lines = low.replace("*", "").splitlines()
    for g in gaps:
        if not any(line.lstrip("- ").startswith(g.lower() + ":") and "?" in line for line in lines):
            return f"Draft had no question for {g}"
    if "$" in text or "%" in text:
        return "Draft added a figure"
    return ""


def brief(deal: dict, gaps: list[tuple[str, str]], visitor: str = "", chat=gateway) -> dict:
    names = [n for n, _ in gaps]
    facts = "; ".join(e["note"] for e in deal["evidence"].values() if e["note"])
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"Account: {deal['account']}\nKnown: {facts}\nGaps: {', '.join(names)}",
                               visitor)
            reason = problem(text, names)
            if not reason:
                return {"text": text, "source": label, "checked": "Asks one question for every gap, adds no figures"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    text = f"Before the next meeting with {deal['account']}, get answers to these.\n" + "\n".join(
        f"{n}: {q}" for n, q in gaps)
    return {"text": text, "source": "Standard questions (no model)", "checked": reason}
