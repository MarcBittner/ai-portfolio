"""Report: code computes every figure; a model may narrate; the verifier drops anything unsupported."""

import re

FAULTY_DRAFT = (
    "Interest is strong, with mean intent of {mean_wrong} out of 5. "
    "Respondent [R99] said the plan is a must-have. "
    "Most respondents named {top_theme} as the deciding factor [{rid}]. "
    "The simulation expects {adopt_wrong}% adoption at the study price."
)

_NUM = re.compile(r"\$?\d+(?:\.\d+)?%?")
_ID = re.compile(r"\[?\bR\d{2,3}\b\]?")


def facts_for(a: dict) -> dict:
    return {
        "n": a["n"], "mean_intent": a["mean_intent"], "top2_pct": a["top2_pct"],
        "top_theme": a["themes"][0]["theme"] if a["themes"] else "none",
        "top_theme_pct": a["themes"][0]["pct"] if a["themes"] else 0,
        "price": a["price"], "adoption_pct": a["adoption_pct"],
        "adoption_lo": a["adoption_lo"], "adoption_hi": a["adoption_hi"],
        "best_price": a["best_price"], "uncoded": a["uncoded"],
    }


def numbers_allowed(facts: dict) -> set[float]:
    return {round(float(v), 1) for v in facts.values() if isinstance(v, int | float)}


def deterministic_report(facts: dict, quote_ids: list[str]) -> list[str]:
    cite = f" [{quote_ids[0]}]" if quote_ids else ""
    return [
        (f"{facts['n']} respondents were interviewed; mean purchase intent at ${facts['price']:.0f} is "
         f"{facts['mean_intent']} out of 5 and {facts['top2_pct']}% rate it 4 or 5."),
        (f"The most common deciding factor is {facts['top_theme']} ({facts['top_theme_pct']}% of coded "
         f"answers){cite}."),
        (f"In the market simulation {facts['adoption_pct']}% of buyers adopt at ${facts['price']:.0f} "
         f"(90% band {facts['adoption_lo']}% to {facts['adoption_hi']}%); revenue peaks at ${facts['best_price']}."),
    ]


def verify(draft: str, facts: dict, panel_ids: set[str]) -> dict:
    """Split the draft into sentences; keep only those whose cited ids exist and whose numbers match."""
    allowed = numbers_allowed(facts)
    kept, removed = [], []
    for sent in re.split(r"(?<=[.!?])\s+", draft.strip()):
        if not sent:
            continue
        bad_ids = [i.strip("[]") for i in _ID.findall(sent) if i.strip("[]") not in panel_ids]
        bad_nums = []
        for raw in _NUM.findall(_ID.sub("", sent)):
            v = float(raw.strip("$%"))
            if raw.isdigit() and v <= max(5, facts["n"]):
                continue
            if not any(abs(v - a) <= max(0.06, 0.005 * a) for a in allowed):
                bad_nums.append(raw)
        if bad_ids or bad_nums:
            removed.append({"sentence": sent, "unknown_ids": bad_ids, "unverified_numbers": bad_nums})
        else:
            kept.append(sent)
    return {"kept": kept, "removed": removed}
