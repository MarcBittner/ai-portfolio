EXAMPLES = [
    {"id": "northbound", "customer": "northbound",
     "title": "Freight carrier: re-typed delivery confirmations",
     "task": "Handle this engagement end to end for northbound."},
    {"id": "larkspur", "customer": "larkspur",
     "title": "Bookkeeping firm: copied card payments",
     "task": "Handle this engagement end to end for larkspur."},
    {"id": "ridgeback", "customer": "ridgeback",
     "title": "Support desk: an automation that drops pages",
     "task": "Handle this engagement end to end for ridgeback."},
]
STAGE_TASKS = {
    "analyze": "Analyze customer {c}: find candidates and risks.",
    "generate": "Generate the integration for {c} and validate it.",
    "diagnose": "Diagnose why the integration fails for {c}.",
    "payoff": "Measure the payoff for {c}.",
}
