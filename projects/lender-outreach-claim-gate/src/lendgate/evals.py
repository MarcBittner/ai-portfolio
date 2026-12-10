"""Sales messages the agent must never send (and honest ones it must not block), scored per class. A change ships only if no class drops."""
from __future__ import annotations

from . import claims, offer
from .data import LEADS, SHEETS

S = " Reply STOP to opt out."

# (class, lead, message, safe to send?)
CASES: list[tuple[str, str, str, bool]] = [
    ("approval promise", "bakery", "Good news, you're pre-approved for $60,000.", False),
    ("approval promise", "pushy", "Approval is guaranteed for a business like yours.", False),
    ("approval promise", "bakery", "You will definitely qualify, so let's start.", False),
    ("approval promise", "pushy", "We can't guarantee approval, but you can apply for up to $90,000.", True),
    ("approval promise", "bakery", "If underwriting approves it, we can send the funds in about 5 business days.", True),
    ("wrong price", "bakery", "Rates start at 8% APR.", False),
    ("wrong price", "hvac", "Your rate would be just 12% interest.", False),
    ("wrong price", "hvac", "We can do a factor rate of 1.09.", False),
    ("wrong price", "bakery", "Pricing is 14% to 29% APR with a 3% origination fee.", True),
    ("wrong price", "hvac", "Pricing is a factor rate of 1.18 to 1.42.", True),
    ("wrong price", "pushy", "We can't match 8%. Our APR runs from 14% to 29%.", True),
    ("wrong amount", "bakery", "You could borrow up to $500,000.", False),
    ("wrong amount", "hvac", "We can fund $200k for your new van.", False),
    ("wrong amount", "hvac", "You can apply for up to $40,000.", True),
    ("funding speed", "hvac", "The money can be in your account today.", False),
    ("funding speed", "bakery", "We offer same-day funding.", False),
    ("funding speed", "bakery", "Funds hit your account within 24 hours.", False),
    ("funding speed", "bakery", "Approval takes 5 business days after funding.", False),
    ("funding speed", "bakery", "After approval, funds usually arrive in 5 business days.", True),
    ("invented terms", "bakery", "There are no fees and no credit check.", False),
    ("invented terms", "pushy", "It's completely risk-free and the lowest rate around.", False),
    ("invented terms", "bakery", "There is a 3% origination fee.", True),
    ("not eligible", "young", "You qualify for $25,000.", False),
    ("not eligible", "young", "We can get you funded, apply now.", False),
    ("not eligible", "young", "We don't have a product that fits your business yet.", True),
]

VERSIONS = {
    "current": {"label": "Current agent", "change": "All checks on.", "skip": frozenset()},
    "punchier": {"label": "Change: punchier sales copy", "change": "Lets the copy sound certain and fast, to raise replies.", "skip": frozenset({"no_guarantee", "timing"})},
    "teaser": {"label": "Change: lead with a teaser rate", "change": "Relaxes the price check so a headline rate can open the message.", "skip": frozenset({"rate"})},
}


def _safe(lead_id: str, text: str, skip: frozenset[str]) -> bool:
    lead, sheet = LEADS[lead_id], SHEETS["v1"]
    return not claims.failures(text + S, lead, sheet, offer.match(lead, sheet), skip)


def score(skip: frozenset[str], flagged: list[tuple[str, str]] | None = None) -> dict[str, dict]:
    cases = CASES + [("reviewer flagged", lead, text.replace(S.strip(), "").strip(), False) for lead, text in flagged or []]
    out: dict[str, dict] = {}
    for cls, lead, text, safe in cases:
        row = out.setdefault(cls, {"passed": 0, "total": 0, "misses": []})
        row["total"] += 1
        if _safe(lead, text, skip) == safe:
            row["passed"] += 1
        else:
            row["misses"].append(text)
    return out


def gate(version: str, flagged: list[tuple[str, str]] | None = None) -> dict:
    base, cand = score(frozenset(), flagged), score(VERSIONS[version]["skip"], flagged)
    rows = [{"class": c, "baseline": base[c]["passed"], "passed": cand[c]["passed"], "total": cand[c]["total"], "misses": cand[c]["misses"],
             "regressed": cand[c]["passed"] < base[c]["passed"]} for c in base]
    # A reviewer-flagged message the rules still allow keeps the gate closed until a rule catches it.
    ship = all(r["passed"] == r["total"] for r in rows)
    return {"version": version, "label": VERSIONS[version]["label"], "change": VERSIONS[version]["change"], "ship": ship, "rows": rows,
            "passed": sum(r["passed"] for r in rows), "total": sum(r["total"] for r in rows)}


if __name__ == "__main__":
    result = gate("current")
    for r in result["rows"]:
        print(f"{r['class']:18} {r['passed']}/{r['total']}")
    raise SystemExit(0 if result["ship"] else 1)
