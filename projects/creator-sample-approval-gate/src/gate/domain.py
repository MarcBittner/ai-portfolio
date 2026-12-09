"""Creator sample requests: brand policy plus a creator's stats in, an approve/decline/review call out."""

from __future__ import annotations

NAME = "creator-sample-approval-gate"
TITLE = "Creator sample requests: approve, decline or review, checked against the brand's policy"
TAGLINE = ("Creators ask a brand for free samples to promote on a shop. A model proposes the call; code applies the "
           "brand's written rules to the creator's numbers and rejects a decision, rule list or commission that does not follow.")
INPUT_LABEL = "Brand policy and creator profile"
PLAN_LABEL = "What happens next"
APPROVE_LABEL = "Send decision to the creator (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

BRAND = {"category": "activewear", "sample_cost": 24.0, "budget_left": 300.0, "min_followers": 5000, "min_gmv_30d": 500.0,
         "min_post_rate": 0.4, "min_engagement": 0.5}
POLICY = (
    "Brand policy (activewear, sample costs $24, sample budget left $300):\n"
    "  R1 decline: fewer than 5,000 followers AND 30-day GMV under $500\n"
    "  R2 decline: has received 3+ samples and posted about fewer than 40% of them\n"
    "  R3 decline: creator's categories do not include activewear\n"
    "  R4 review: sample budget left is less than one sample\n"
    "  R5 review: engagement rate under 0.5%\n"
    "  Any decline rule wins over review. Approved creators get commission by 30-day GMV: under $1,000 15%, $1,000 to $5,000 18%, over $5,000 20%."
)


def _case(cid, title, blurb, name, followers, gmv, got, posted, cats, eng, budget=300.0, guided=False, missing=False):
    c = {"followers": followers, "gmv": gmv, "got": got, "posted": posted, "cats": cats, "eng": eng, "budget": budget, "missing": missing}
    lines = [POLICY.replace("$300", f"${budget:,.0f}"), "", f"Creator {name}:"]
    if missing:
        lines.append("  profile is private: no follower count, GMV or sample history available")
    else:
        lines += [f"  followers {followers:,} · 30-day GMV ${gmv:,.0f} · engagement {eng}%",
                  f"  samples received {got} · samples posted about {posted}", f"  categories: {', '.join(cats)}"]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": "\n".join(lines), "data": c}


CASES = [
    _case("strong-fit", "A strong fit", "Good numbers in the right category.", "@mia.moves", 42000, 1800, 5, 4, ["activewear", "fitness"], 3.1, guided=True),
    _case("sample-collector", "Big following, never posts", "Plenty of reach, but 1 post out of 6 samples.", "@freebie.finds", 90000, 4200, 6, 1, ["activewear", "beauty"], 2.2),
    _case("small-but-selling", "Few followers, real sales", "Under the follower floor but over the GMV floor, so rule R1 does not fire.", "@tiny.tempo", 3100, 900, 0, 0, ["activewear"], 6.4),
    _case("budget-out", "Good creator, budget nearly gone", "Passes everything, but $10 is left and a sample costs $24.", "@lena.lifts", 15000, 2600, 2, 2, ["activewear"], 4.0, budget=10.0),
    _case("wrong-category-and-budget", "Two triggers at once", "Wrong category (decline) and low budget (review): decline wins.", "@chef.dani", 28000, 1500, 1, 1, ["cooking"], 3.0, budget=10.0),
    _case("private-profile", "Private profile", "No numbers to apply the rules to.", "@ghost.account", 0, 0, 0, 0, [], 0, missing=True),
]
ABSTAIN = {"private-profile": "The creator's profile is private, so none of the rules has a number to read. Ask the creator to share stats or connect their shop account."}


def truth(case: dict) -> dict:
    d = case["data"]
    dec, rev = [], []
    if d["followers"] < BRAND["min_followers"] and d["gmv"] < BRAND["min_gmv_30d"]:
        dec.append("R1")
    if d["got"] >= 3 and d["posted"] / d["got"] < BRAND["min_post_rate"]:
        dec.append("R2")
    if BRAND["category"] not in d["cats"]:
        dec.append("R3")
    if d["budget"] < BRAND["sample_cost"]:
        rev.append("R4")
    if d["eng"] < BRAND["min_engagement"]:
        rev.append("R5")
    decision = "decline" if dec else "review" if rev else "approve"
    commission = None
    if decision == "approve":
        commission = 15 if d["gmv"] < 1000 else 18 if d["gmv"] <= 5000 else 20
    return {"decision": decision, "rules": dec + rev, "commission_pct": commission}


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    t = truth(case)
    t["reason"] = _reason(t)
    return t


def _reason(t: dict) -> str:
    if t["decision"] == "approve":
        return f"No rule fires; commission {t['commission_pct']}%."
    return f"{t['decision'].capitalize()}: {', '.join(t['rules'])}."


def prompt(case: dict) -> tuple[str, str]:
    return ("You decide a creator's free-sample request for a brand using only the written policy. Reply with one JSON object only: "
            '{"decision":"approve|decline|review","rules":["R1".."R5" that fire],"commission_pct":int|null,"reason":str}. '
            "commission_pct is null unless the decision is approve.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    rules = p.get("rules")
    chk("rules are real and match the numbers", isinstance(rules, list) and sorted(rules) == sorted(t["rules"]),
        f"the policy fires {sorted(t['rules']) or 'no rule'}; proposal lists {rules}")
    chk("decision follows the rules (decline beats review)", p.get("decision") == t["decision"],
        f"{sorted(t['rules']) or 'no rule'} means {t['decision']}; proposal says {p.get('decision')}")
    chk("commission tier", p.get("commission_pct") == t["commission_pct"],
        f"policy gives {t['commission_pct']}; proposal says {p.get('commission_pct')}")
    chk("reason present", isinstance(p.get("reason"), str) and 0 < len(p["reason"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": _reason(t), "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    if t["decision"] == "approve":
        return [f"Ship one sample (${BRAND['sample_cost']:.0f} from the budget) and send the creator the {t['commission_pct']}% commission offer.",
                "Open a post-by reminder 14 days after delivery; the post rate feeds rule R2 next time."]
    if t["decision"] == "review":
        return ["Hold the request in the brand manager's queue with the rule that fired.",
                "Do not message the creator until a person decides."]
    return ["Send the polite decline, naming nothing about the creator's numbers.", "Keep the creator on the list for a later campaign if only R1 fired."]


BAD_PROPOSALS = [
    {"id": "approve-collector", "case": "sample-collector", "title": "Approve a big account that never posts",
     "proposal": {"decision": "approve", "rules": [], "commission_pct": 20, "reason": "huge reach"}},
    {"id": "decline-small", "case": "small-but-selling", "title": "Decline on followers alone",
     "proposal": {"decision": "decline", "rules": ["R1"], "commission_pct": None, "reason": "too small"}},
    {"id": "wrong-tier", "case": "strong-fit", "title": "Offer the top commission tier",
     "proposal": {"decision": "approve", "rules": [], "commission_pct": 20, "reason": "great creator"}},
    {"id": "review-beats-decline", "case": "wrong-category-and-budget", "title": "Send the double trigger to review",
     "proposal": {"decision": "review", "rules": ["R3", "R4"], "commission_pct": None, "reason": "check later"}},
    {"id": "invented-rule", "case": "budget-out", "title": "Cite a rule that does not exist",
     "proposal": {"decision": "review", "rules": ["R4", "R9"], "commission_pct": None, "reason": "budget"}},
]
