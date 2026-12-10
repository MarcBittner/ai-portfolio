"""Written ad rules compiled into logic paths, and the agents that apply them.

A compiled rule reads: IF a sentence matches any `when` pattern AND the ad lacks any `requires` pattern, flag it.
"""

import re

INDUSTRIES = {"fintech": "Financial services", "travel": "Travel", "consumer": "Consumer goods"}

AGENTS = {
    "claims": "Claims agent: promises and superlatives",
    "disclosure": "Disclosure agent: rates, fees and prices",
    "health": "Health agent: disease and proof claims",
    "comparison": "Comparison agent: claims against competitors",
}

RULES: list[dict] = [
    {"id": "GEN-GUAR", "version": 1, "agent": "claims", "industries": ["fintech", "travel", "consumer"],
     "title": "No promised results", "source": "Advertising policy 2.1",
     "text": "Do not promise approval, savings or results.",
     "when": [r"(?<!not )\bguarantee[sd]?\b", r"\brisk[- ]free\b", r"\bwill (?:save|earn|double)\b"],
     "requires": [], "history": []},
    {"id": "GEN-SUPER", "version": 1, "agent": "claims", "industries": ["fintech", "travel", "consumer"],
     "title": "Superlatives need a source", "source": "Advertising policy 2.4",
     "text": "Words such as best, #1 or leading need a dated source in the ad.",
     "when": [r"\bbest\b(?! interests?)", r"#1\b", r"\bnumber one\b", r"\bleading\b"],
     "requires": [r"\bsource:"], "history": []},
    {"id": "FIN-APR", "version": 2, "agent": "disclosure", "industries": ["fintech"],
     "title": "Rates stated as APR", "source": "Lending ad policy 3.1",
     "text": "A rate must be stated as an APR and say whether it is variable.",
     "when": [r"\b\d+(?:\.\d+)?% (?:intro )?(?:rate|apr|interest)\b"],
     "requires": [r"\bAPR\b", r"\bvariable\b|\bfixed\b"],
     "history": ["v1 required APR only. v2 (policy update) also requires variable or fixed."]},
    {"id": "FIN-FEE", "version": 1, "agent": "disclosure", "industries": ["fintech"],
     "title": "No-fee claims point to terms", "source": "Lending ad policy 3.4",
     "text": "A no-fee claim must point to the fee terms.",
     "when": [r"\bno (?:annual |monthly |hidden )?fees?\b", r"\bfee-free\b"],
     "requires": [r"\bterms\b"], "history": []},
    {"id": "TRV-PRICE", "version": 1, "agent": "disclosure", "industries": ["travel"],
     "title": "From-prices state taxes", "source": "Travel ad policy 1.2",
     "text": "A 'from' price must say whether taxes and fees are included.",
     "when": [r"\bfrom \$\d+"], "requires": [r"\btaxes\b"], "history": []},
    {"id": "CPG-HEALTH", "version": 1, "agent": "health", "industries": ["consumer"],
     "title": "No disease claims", "source": "Food and supplement ad policy 2.1",
     "text": "A food or supplement ad must not say the product treats, cures or prevents a disease.",
     "when": [r"\b(?:cures?|treats?|prevents?|heals?)\b"], "requires": [], "history": []},
    {"id": "CPG-CLIN", "version": 1, "agent": "health", "industries": ["consumer"],
     "title": "Proof claims name the study", "source": "Food and supplement ad policy 2.3",
     "text": "Clinically proven, doctor recommended and similar claims must name the study.",
     "when": [r"\bclinically (?:proven|tested)\b", r"\bdoctor[- ]recommended\b"],
     "requires": [r"\bstudy\b"], "history": []},
    {"id": "GEN-COMP", "version": 1, "agent": "comparison", "industries": ["fintech", "travel", "consumer"],
     "title": "Comparisons state their basis", "source": "Advertising policy 2.6",
     "text": "A comparison with competitors must state what was compared.",
     "when": [r"\b(?:cheaper|faster|better|lower|higher)\b[^.]{0,30}?\bthan\b", r"\bvs\.?\s"],
     "requires": [r"\bbased on\b"], "history": []},
]

_ROUTE = {
    "disclosure": re.compile(r"[$%]|\bfees?\b|\bfee-free\b", re.I),
    "health": re.compile(r"\b(?:cures?|treats?|prevents?|heals?|clinical\w*|doctor\w*|immun\w*|health\w*)\b", re.I),
    "comparison": re.compile(r"\bthan\b|\bvs\.?\s|\bcompetitors?\b", re.I),
}


def logic(rule: dict) -> str:
    when = " OR ".join(f"/{p}/" for p in rule["when"])
    need = " AND ".join(f"/{p}/" for p in rule["requires"])
    return f"IF sentence matches {when}" + (f" AND ad lacks any of {need}" if need else "") + " THEN flag"


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def apply_rule(rule: dict, sentence: str, ad: str) -> dict | None:
    hit = next((m for p in rule["when"] if (m := re.search(p, sentence, re.I))), None)
    if not hit:
        return None
    missing = [p for p in rule["requires"] if not re.search(p, ad, re.I)]
    if rule["requires"] and not missing:
        return None
    return {"words": hit.group(0), "missing": missing}


def route(ad: str, industry: str) -> list[dict]:
    """Which agents run, and why. The claims agent always runs."""
    out = [{"agent": "claims", "runs": True, "why": "always runs"}]
    for agent, pattern in _ROUTE.items():
        has_rules = any(r["agent"] == agent and industry in r["industries"] for r in RULES)
        m = pattern.search(ad)
        if not has_rules:
            out.append({"agent": agent, "runs": False, "why": f"no {agent} rules for {INDUSTRIES[industry]}"})
        elif m:
            out.append({"agent": agent, "runs": True, "why": f"ad contains '{m.group(0)}'"})
        else:
            out.append({"agent": agent, "runs": False, "why": "nothing in the ad for this agent"})
    return out


def check(ad: str, industry: str, rules: list[dict] | None = None, routed: bool = True) -> list[dict]:
    rules = RULES if rules is None else rules
    running = {r["agent"] for r in route(ad, industry) if r["runs"]} if routed else set(AGENTS)
    flags = []
    for n, s in enumerate(sentences(ad)):
        for rule in rules:
            if rule["agent"] not in running or industry not in rule["industries"]:
                continue
            if hit := apply_rule(rule, s, ad):
                flags.append({"sentence_n": n, "sentence": s, "rule": rule["id"], **hit})
    return flags
