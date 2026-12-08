"""Turn a plain-language security requirement into a list of policy templates.

The model only chooses template ids from a fixed catalogue; code discards anything
else, so a model can never write a rule. Each proposed template is then checked
against the requirement text with keyword patterns: templates both agree on are
selected, templates only the model proposes are offered unselected, and templates
only the patterns find are selected. If the model gives nothing valid, the
keyword drafter answers and the result says so.
"""

import re

from fleet_controls import llm
from fleet_controls.policy import TEMPLATES

_P = {
    "push_needs_approval": [r"\bpush(es)?\b"],
    "block_prod_credentials": [r"\bprod(uction)?\b.*\b(cred\w*|keys?|secrets?|aws|cloud)\b",
                               r"\b(cred\w*|keys?)\b.*\bprod(uction)?\b"],
    "contractor_no_customer_data": [r"\b(contractors?|externals?|vendors?)\b.*\b(customer|pii|personal)\b",
                                    r"\b(customer|pii|personal)\b.*\b(contractors?|externals?|vendors?)\b"],
    "block_secret_files": [r"\.env\b", r"\bssh\b", r"\bkey files?\b", r"\bsecret files?\b", r"\bprivate keys?\b"],
    "contractor_read_only": [r"\b(contractors?|externals?)\b.*\b(read[- ]only|no writes?|not write)\b"],
    "sudo_denied": [r"\bsudo\b", r"\bprivilege escalation\b"],
    "pii_needs_approval": [r"\b(customer|pii)\b.*\b(approv\w*|human|review\w*)\b"],
}

CATALOGUE = "\n".join(f"{tid}: {t['title']}" for tid, t in TEMPLATES.items())
SYSTEM = (
    "You choose security policy templates. Reply with only template ids from this list, "
    "comma separated, no other words.\n" + CATALOGUE
)


def keyword_draft(requirement: str) -> list[str]:
    chosen: set[str] = set()
    for sentence in re.split(r"[.;\n]+", requirement.lower()):
        for tid, pats in _P.items():
            if any(re.search(p, sentence) for p in pats):
                chosen.add(tid)
    return sorted(chosen)


def parse_ids(text: str) -> tuple[list[str], list[str]]:
    kept, dropped = [], []
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text.lower()):
        if tok in TEMPLATES:
            if tok not in kept:
                kept.append(tok)
        elif "_" in tok:
            dropped.append(tok)
    return kept, dropped


def draft(requirement: str, visitor: str = "") -> dict:
    ans = llm.chat(SYSTEM, requirement.strip()[:400], visitor=visitor, max_tokens=60, timeout=60)
    proposed, dropped = parse_ids(ans.text) if ans.text else ([], [])
    rules = keyword_draft(requirement)
    if proposed:
        method = "model proposal checked against the requirement text"
        agreed = [t for t in proposed if t in rules]
        model_only = [t for t in proposed if t not in rules]
        rules_only = [t for t in rules if t not in proposed]
    else:
        method, agreed, model_only, rules_only = "keyword drafter (model gave no valid template)", [], [], rules
    return {
        "templates": sorted(agreed + rules_only),
        "agreed": agreed,
        "model_only": model_only,
        "rules_only": rules_only,
        "method": method,
        "dropped": dropped,
        "model_text": ans.text,
        "tier": ans.tier,
        "label": ans.label,
        "model": ans.model,
        "latency_ms": ans.latency_ms,
        "error": ans.error,
    }
