"""Plain-language explanation of a decision. Code decides; the model only phrases it.

The reply is accepted only if it cites the deciding rule id; otherwise a fixed
sentence built from the rule's own note is shown instead.
"""

from fleet_controls import llm

SYSTEM = (
    "You are a security console. In one short sentence for a developer, say why the agent action got the "
    "given decision. Do not suggest editing the policy; if the decision is deny tell them to ask an admin, if approve "
    "say a human must confirm. You must mention the rule id exactly as given. No preamble."
)


def fixed(effect: str, rules: list[str], reason: str) -> str:
    rid = rules[0] if rules else "default-deny"
    nxt = {"deny": "Ask an admin to change the policy if this is needed.",
           "approve": "A human approver must confirm before it runs.",
           "allow": "No action needed."}[effect]
    return f"{effect.capitalize()} by {rid}: {reason}. {nxt}"


def explain(role: str, kind: str, value: str, effect: str, rules: list[str], reason: str, visitor: str = "") -> dict:
    base = fixed(effect, rules, reason)
    prompt = f"role={role} action={kind}:{value[:120]} decision={effect} rule={rules[0] if rules else 'default-deny'} note={reason[:120]}"
    ans = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=50, timeout=60)
    text = ans.text
    if text and text[-1] not in ".!?" and "." in text:
        text = text[: text.rindex(".") + 1]
    cited = bool(text) and (rules[0] if rules else "default-deny") in text
    return {
        "text": text if cited else base,
        "source": "model" if cited else "fixed template",
        "why_fixed": "" if cited else ("model reply did not cite the rule id" if ans.text else (ans.error or "no model reply")),
        "tier": ans.tier,
        "label": ans.label,
        "model": ans.model,
    }
