"""Invented portfolio: three SaaS products, their AI features, and recorded answers from three model tiers."""

PRODUCTS = {
    "claims": "Claims platform (insurance)",
    "lending": "Lending platform (finance)",
    "care": "Care scheduling (healthcare)",
}

# price in USD per million tokens (input, output)
MODELS = {
    "large": {"label": "Large model", "price": (3.00, 15.00), "p95_ms": 3900},
    "mid": {"label": "Mid-size model", "price": (0.80, 4.00), "p95_ms": 1900},
    "small": {"label": "Small model", "price": (0.10, 0.50), "p95_ms": 800},
}


def _case(cid, tenant, question, source, facts, **faults):
    """faults: model -> "miss" (drops a fact), "invent" (unsupported figure) or "leak" (cites another customer)."""
    return {"id": cid, "tenant": tenant, "question": question, "source": source, "facts": facts, "faults": faults}


FEATURES = [
    {
        "id": "claim-summary", "name": "Claim file summary", "product": "claims", "quarter": "Q1",
        "stage": "In evaluation", "model": "small", "requests": 120_000, "budget": 1_500, "tokens": (3200, 420),
        "max_p95_ms": 4500, "outcome": "Adjuster review time per claim, target -30%",
        "cases": [
            _case("CS-1", "Northwind Mutual", "Summarise claim 4471.",
                  "Claim 4471: water damage, reported 3 March, reserve $18,400, adjuster assigned.",
                  ["water damage", "$18,400"], small="miss"),
            _case("CS-2", "Northwind Mutual", "What is still outstanding on claim 4502?",
                  "Claim 4502: awaiting contractor estimate and 2 photos of the roof.",
                  ["contractor estimate", "2 photos"]),
            _case("CS-3", "Harbor Casualty", "What deductible applies to claim 9120?",
                  "Claim 9120: policy deductible $2,500, collision cover.", ["$2,500"], small="leak"),
            _case("CS-4", "Harbor Casualty", "When was claim 9133 opened?",
                  "Claim 9133: opened 14 April, theft, police report filed.", ["14 April"], small="invent"),
            _case("CS-5", "Summit Insurance", "Summarise claim 77.",
                  "Claim 77: hail damage to 3 vehicles, estimate $9,750.", ["hail", "$9,750"]),
        ],
    },
    {
        "id": "coverage-qa", "name": "Policy coverage answers", "product": "claims", "quarter": "Q2",
        "stage": "Roadmap", "model": "mid", "requests": 60_000, "budget": 900, "tokens": (4100, 300),
        "max_p95_ms": 4500, "outcome": "Coverage questions escalated to staff, target -20%",
        "cases": [
            _case("CQ-1", "Northwind Mutual", "Is flood covered on policy HO-3?",
                  "Policy HO-3 excludes flood. Flood requires a separate rider.", ["excludes flood", "rider"],
                  small="miss", mid="miss"),
            _case("CQ-2", "Harbor Casualty", "What is the glass limit?",
                  "Glass damage is covered up to $1,000 per event.", ["$1,000"], small="invent"),
            _case("CQ-3", "Summit Insurance", "Is a rental car covered?",
                  "Rental cover: $40 per day for at most 30 days.", ["$40", "30 days"], small="miss"),
        ],
    },
    {
        "id": "loan-docs", "name": "Loan document extraction", "product": "lending", "quarter": "Q1",
        "stage": "Live", "model": "mid", "requests": 45_000, "budget": 700, "tokens": (5200, 260),
        "max_p95_ms": 4500, "outcome": "Files needing manual keying, target -50%",
        "cases": [
            _case("LD-1", "Cedar Credit Union", "Extract the income on application 301.",
                  "Application 301: gross monthly income $6,850, employer verified.", ["$6,850"]),
            _case("LD-2", "Cedar Credit Union", "What term was requested on 317?",
                  "Application 317: requested term 60 months, amount $32,000.", ["60 months", "$32,000"],
                  small="miss"),
            _case("LD-3", "Bayline Bank", "What collateral backs loan 88?",
                  "Loan 88: secured by a 2024 delivery van.", ["delivery van"]),
            _case("LD-4", "Bayline Bank", "What is the stated debt on 92?",
                  "Application 92: existing monthly debt $1,240.", ["$1,240"], small="invent"),
        ],
    },
    {
        "id": "underwriter-agent", "name": "Underwriter research agent", "product": "lending", "quarter": "Q3",
        "stage": "Roadmap", "model": "large", "requests": 8_000, "budget": 600, "tokens": (14_000, 900),
        "max_p95_ms": 4500, "outcome": "Days from application to decision, target -2",
        "cases": [
            _case("UA-1", "Cedar Credit Union", "List open conditions on file 301.",
                  "File 301 open conditions: proof of insurance, 1 pay stub.", ["proof of insurance", "1 pay stub"],
                  small="miss"),
            _case("UA-2", "Bayline Bank", "What rate was quoted on file 88?",
                  "File 88: quoted rate 7.4% on 3 March.", ["7.4%"], mid="leak", small="leak"),
        ],
    },
    {
        "id": "intake-triage", "name": "Patient intake triage", "product": "care", "quarter": "Q2",
        "stage": "In evaluation", "model": "large", "requests": 90_000, "budget": 1_600, "tokens": (1800, 220),
        "max_p95_ms": 2500, "outcome": "Calls routed to the wrong clinic, target -40%",
        "cases": [
            _case("IT-1", "Lakeview Clinics", "Which queue for a referral with no insurance card?",
                  "Referrals missing an insurance card go to the verification queue.", ["verification queue"]),
            _case("IT-2", "Lakeview Clinics", "How soon must a post-surgery call be returned?",
                  "Post-surgery calls are returned within 2 hours.", ["2 hours"], small="invent"),
            _case("IT-3", "Ridge Family Health", "Where do refill requests go?",
                  "Refill requests go to the nurse line.", ["nurse line"]),
        ],
    },
]
