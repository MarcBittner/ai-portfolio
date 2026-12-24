"""An invented supplement brand: its costs, its quarter, ten pilots and one claim still in the inbox."""

ECONOMICS = {"order_value": 58, "product_cost_pct": 21, "payment_fee_pct": 3, "shipping_cost": 8.2}
LIMITS = {"build_weeks": 26, "cash": 60_000, "rollouts_per_team": 1, "sureness": "95"}

PILOTS = [
    {
        "id": "cancel-save-agent", "name": "Cancel-save agent", "team": "Retention",
        "unit_name": "subscribers who pressed Cancel", "success_name": "still subscribed 60 days later",
        "claim": 3_244_000, "claim_basis": "Every subscriber the agent talked to who is still here, at full price",
        "comparison": "random",
        "ai": {"units": 3100, "successes": 1178, "giveaways": 27_900},
        "control": {"units": 3080, "successes": 893, "giveaways": 9_240},
        "annual_units": 46_000, "value_kind": "orders", "orders_per_success": 3.2,
        "run_cost": 36_000, "setup_cost": 12_000, "build_weeks": 6,
    },
    {
        "id": "product-finder-quiz", "name": "Product finder quiz", "team": "E-commerce",
        "unit_name": "site visitors", "success_name": "ordered in the same week",
        "claim": 3_216_000, "claim_basis": "All orders from visitors who saw the quiz",
        "comparison": "random",
        "ai": {"units": 48_200, "successes": 2121}, "control": {"units": 48_050, "successes": 1826},
        "annual_units": 900_000, "value_kind": "orders", "orders_per_success": 1.4,
        "run_cost": 42_000, "setup_cost": 18_000, "build_weeks": 9,
    },
    {
        "id": "ad-variant-studio", "name": "Ad variant studio", "team": "Creative",
        "unit_name": "people reached", "success_name": "first order within 14 days",
        "claim": 4_209_000, "claim_basis": "Ad platform credit for every order after an AI-made ad",
        "comparison": "random",
        "ai": {"units": 410_000, "successes": 1305, "giveaways": 19_500},
        "control": {"units": 410_000, "successes": 1214, "giveaways": 19_500},
        "annual_units": 12_000_000, "value_kind": "orders", "orders_per_success": 1.9,
        "run_cost": 48_000, "setup_cost": 8_000, "build_weeks": 3,
    },
    {
        "id": "care-answer-agent", "name": "Care answer agent", "team": "Customer care",
        "unit_name": "tickets", "success_name": "closed without a person, no repeat in 7 days",
        "claim": 271_000, "claim_basis": "All tickets closed by the agent, at 7.5 minutes each",
        "comparison": "random",
        "ai": {"units": 6400, "successes": 2752}, "control": {"units": 6350, "successes": 508},
        "annual_units": 210_000, "value_kind": "hours", "minutes_per_success": 7.5, "hourly_cost": 24,
        "budget_cut": 165_000, "run_cost": 58_000, "setup_cost": 20_000, "build_weeks": 8,
        "safety": {"name": "Health advice given instead of a hand-off", "checked": 600, "bad": 11, "limit_pct": 1},
    },
    {
        "id": "stock-forecast", "name": "Stock forecast", "team": "Operations",
        "unit_name": "product weeks", "success_name": "in stock all week",
        "claim": 423_000, "claim_basis": "Extra sales against products planned the old way",
        "comparison": "random",
        "ai": {"units": 780, "successes": 718}, "control": {"units": 780, "successes": 663},
        "annual_units": 9_400, "value_kind": "orders", "orders_per_success": 11,
        "run_cost": 40_000, "setup_cost": 45_000, "build_weeks": 12,
    },
    {
        "id": "invoice-coding", "name": "Invoice coding", "team": "Finance",
        "unit_name": "supplier invoices", "success_name": "posted without a person",
        "claim": 93_000, "claim_basis": "Six minutes for each invoice the tool posted",
        "comparison": "random",
        "ai": {"units": 1200, "successes": 948}, "control": {"units": 1180, "successes": 94},
        "annual_units": 31_000, "value_kind": "hours", "minutes_per_success": 6, "hourly_cost": 38,
        "budget_cut": 52_000, "run_cost": 9_000, "setup_cost": 4_000, "build_weeks": 3,
    },
    {
        "id": "ai-search-visibility", "name": "AI search visibility", "team": "Growth",
        "unit_name": "assistant answers checked", "success_name": "our product was recommended",
        "claim": 640_000, "claim_basis": "What the same exposure would cost in paid search",
        "comparison": "random",
        "ai": {"units": 1440, "successes": 389}, "control": {"units": 1440, "successes": 262},
        "annual_units": 520_000, "value_kind": "orders", "orders_per_success": None,
        "run_cost": 30_000, "setup_cost": 10_000, "build_weeks": 4,
    },
    {
        "id": "brief-and-copy-drafts", "name": "Brief and copy drafts", "team": "Creative",
        "unit_name": "drafts", "success_name": "approved without a rewrite",
        "claim": 167_000, "claim_basis": "45 minutes for each draft approved",
        "comparison": "random",
        "ai": {"units": 320, "successes": 250}, "control": {"units": 310, "successes": 140},
        "annual_units": 5_200, "value_kind": "hours", "minutes_per_success": 45, "hourly_cost": 55,
        "budget_cut": 0, "run_cost": 12_000, "setup_cost": 0, "build_weeks": 1,
    },
    {
        "id": "marketplace-listing-writer", "name": "Marketplace listing writer", "team": "Marketplace",
        "unit_name": "listing visits", "success_name": "ordered",
        "claim": 919_000, "claim_basis": "Orders this month against last month",
        "comparison": "before",
        "ai": {"units": 61_000, "successes": 7015}, "control": {"units": 58_400, "successes": 6190},
        "annual_units": 1_600_000, "value_kind": "orders", "orders_per_success": 1.1,
        "run_cost": 15_000, "setup_cost": 6_000, "build_weeks": 3,
    },
    {
        "id": "retail-pitch-decks", "name": "Retail pitch decks", "team": "Retail",
        "unit_name": "buyer pitches", "success_name": "product listed",
        "claim": 1_183_000, "claim_basis": "Every listing won with an AI-written deck",
        "comparison": "random",
        "ai": {"units": 90, "successes": 17}, "control": {"units": 88, "successes": 19},
        "annual_units": 360, "value_kind": "orders", "orders_per_success": 300,
        "run_cost": 14_000, "setup_cost": 3_000, "build_weeks": 2,
    },
]

NOTE = {
    "about": {
        "name": "Win-back writer", "team": "Retention", "unit_name": "customers silent for 90 days",
        "success_name": "ordered within 60 days", "takes_from": "cancel-save-agent",
    },
    "note": (
        "Win-back writer: great first month!\n"
        "The tool wrote a personal message to customers who had been silent for 90 days. "
        "615 of 8,200 customers placed an order within 60 days. "
        "They got $3,280 in discounts. "
        "We have about 130,000 customers a year who go silent, and a customer who comes back places 1.8 orders "
        "in the next 12 months. That is worth $1,018,000 a year.\n"
        "The licence costs $15,000 a year. Setup is $6,000 one-off and 4 weeks of build time.\n"
        "Can we roll it out to everyone now?"
    ),
    "reply": (
        "Reply from Retention:\n"
        "Yes, we kept a group back. The people were split at random. "
        "The held-back group got our usual email: 205 of 4,100 placed an order in the same 60 days. "
        "The usual email had no discount."
    ),
}
