"""Invented pipeline: open deals for the forecast call and closed quarters for the backtest."""

import copy
import random

from . import hygiene

BUYER = {
    "metrics": "We want to cut cluster builds from three weeks to two days.",
    "economic_buyer": "I own the budget for this platform, so I approve it.",
    "decision_criteria": "It must run the same way in the data centre and at the plants.",
    "decision_process": "The architecture board reviews it in week two, then it goes to the CIO.",
    "paper_process": "Procurement needs a purchase order through our framework agreement.",
    "pain": "Every upgrade is manual and the drift caused an outage in the spring.",
    "champion": "I will present this to the steering group myself.",
    "competition": "We are also looking at whether to build it ourselves.",
    "why_change": "We can't keep running three tools for three kinds of cluster.",
    "why_now": "The hypervisor licence renewal lands by June.",
    "why_us": "You were the only one that showed edge and data centre in one place.",
}
BAD = [
    "Honestly the budget is not approved until next fiscal.",
    "I am not sure we get to this before the summer, we may pause.",
    "There is a reorg and our sponsor moved teams.",
]
TECH = [
    "The sites are air-gapped and we have not seen an install there.",
    "I am worried the identity integration will fail with our directory.",
    "We have 1200 virtual machines to move.",
    "The GPU sharing is what we haven't seen working.",
    "Half the operations team is new to Kubernetes.",
]
SELLER = "Thanks. Let me show you how fleet upgrades would work for you."

FILL = {
    "account": "set", "owner": "set", "use_case": "Edge fleet management", "lead_source": "Partner referral",
    "next_step": "Validation readout", "next_step_in_days": 6, "primary_contact": "set", "pain": "Manual upgrades",
    "clusters": 40, "sites": 120, "current_platform": "Hypervisor and scripts", "target_env": "Kubernetes and VMs",
    "champion": "Platform lead", "metric": "Build time", "competitor": "Build in house", "constraints": "Offline sites",
    "route": "Direct", "discovery_logged": True, "poc_plan": "Two-site pilot", "poc_criteria": "Upgrade in 1 hour",
    "se_owner": "set", "integrations": ["Directory", "Ticketing"], "security_review": "Booked",
    "economic_buyer": "VP Infrastructure", "decision_criteria": "One console", "decision_process": "Board then CIO",
    "contact_count": 4, "stage_age_days": 18, "close_date_pushes": 0, "business_case": True, "eb_met": True,
    "budget_source": "Platform budget", "value_estimate": 400000, "coach": "Architect", "quote_issued": True,
    "action_plan": True, "event_date": "June renewal", "procurement_contact": "set", "legal_started": True,
    "paper_process": "Framework order", "signer": "CIO", "poc_passed": True, "security_passed": True,
    "order_form_sent": True,
}
OPTIONAL = sorted({f for _, _, f, _ in hygiene.CHECKS} - {"account", "owner", "amount", "iacv", "close_in_days",
                                                         "forecast_category", "days_since_activity"})


def make_deal(rng, quality, ident, account, stage, amount, forecast, org="commercial"):
    """quality in [0,1] drives how complete the record is and what the buyer says, with noise."""
    deal = {"id": ident, "account": account, "owner": rng.choice(["R. Okafor", "L. Brandt", "M. Ito"]), "org": org,
            "stage": stage, "amount": amount, "iacv": round(amount * 0.8, -3), "forecast_category": forecast,
            "close_in_days": rng.randint(8, 75)}
    for field in OPTIONAL:
        good = rng.random() < 0.35 + 0.62 * quality
        deal[field] = copy.copy(FILL[field]) if good else None
    deal["days_since_activity"] = rng.randint(1, 12) if rng.random() < 0.4 + 0.55 * quality else rng.randint(15, 45)
    said = [BUYER[k] for k in BUYER if rng.random() < quality * 0.75]
    said += [line for line in BAD if rng.random() < (1 - quality) * 0.3]
    said += [line for line in TECH if rng.random() < (1 - quality) * 0.3]
    lines = [{"side": "seller", "who": "Seller", "text": SELLER}]
    lines += [{"side": "buyer", "who": rng.choice(["Platform lead", "Architect", "Director of IT"]), "text": s}
              for s in said]
    deal["calls"] = [{"title": "Latest call", "lines": lines}]
    return deal


# (account, stage, amount, forecast, quality, seed)
OPEN = [
    ("Halvorsen Freight", 4, 420000, "Commit", 0.25, 11),
    ("Bluewater Utilities", 5, 610000, "Commit", 0.92, 2),
    ("Kestrel Health Network", 3, 280000, "Best Case", 0.65, 3),
    ("Orrin Manufacturing", 4, 515000, "Commit", 0.55, 4),
    ("Pallas Retail Group", 2, 190000, "Pipeline", 0.5, 5),
    ("Quillon Telecom", 5, 880000, "Commit", 0.4, 6),
    ("Sandhill Energy", 3, 240000, "Best Case", 0.85, 7),
    ("Tamsin Cloud Services", 2, 330000, "Pipeline", 0.75, 8),
    ("Vesper Logistics", 1, 90000, "Pipeline", 0.45, 9),
]


def open_deals():
    deals = [make_deal(random.Random(seed), q, f"OPP-{1001 + i}", name, stage, amount, fc)
             for i, (name, stage, amount, fc, q, seed) in enumerate(OPEN)]
    gov = make_deal(random.Random(20), 0.7, "OPP-1010", "State records agency", 3, 300000, "Best Case", org="gov")
    broken = make_deal(random.Random(21), 0.6, "OPP-1011", "Wrenfield Labs", 3, 150000, "Pipeline")
    broken["days_since_activity"] = "last Tuesday"
    return {d["id"]: d for d in [*deals, gov, broken]}


def closed_deals(seed=7, per_quarter=60):
    rng = random.Random(seed)
    out = []
    for quarter in ("Q1", "Q2", "Q3", "Q4"):
        for i in range(per_quarter):
            quality = rng.betavariate(2, 2)
            won = rng.random() < min(0.95, max(0.03, (quality - 0.5) * 1.6 + 0.45))
            rep_commit = rng.random() < 0.3 + 0.4 * quality
            deal = make_deal(rng, quality, f"{quarter}-{i}", "Closed account", rng.randint(3, 5),
                             rng.randint(80, 700) * 1000, "Commit" if rep_commit else "Best Case")
            out.append({"quarter": quarter, "won": won, "deal": deal})
    return out
