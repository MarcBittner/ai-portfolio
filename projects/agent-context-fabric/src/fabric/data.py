"""Catalog, agents, tools and eval cases. Everything here is made up."""


def _t(name, domain, desc, terms, cols, joins=()):
    return {"name": name, "domain": domain, "description": desc, "terms": terms,
            "columns": [{"name": c, "class": k} for c, k in cols], "joins": list(joins), "version": 1}


TABLES = [
    _t("fleet.fuel_transactions", "fleet", "One row per fuel purchase made with a fleet card.",
       "fuel purchase gallons station card swipe spend decline",
       [("txn_id", "internal"), ("card_id", "internal"), ("driver_id", "internal"), ("station", "internal"),
        ("gallons", "internal"), ("amount_usd", "internal"), ("status", "internal")],
       ["fleet.drivers", "payments.fleet_cards"]),
    _t("fleet.ev_charging_sessions", "fleet", "Electric vehicle charging sessions from partner networks.",
       "ev electric charging charger kwh session plug network",
       [("session_id", "internal"), ("card_id", "internal"), ("vehicle_id", "internal"), ("network", "internal"),
        ("kwh", "internal"), ("amount_usd", "internal")],
       ["fleet.vehicles", "payments.fleet_cards"]),
    _t("fleet.drivers", "fleet", "Drivers who hold a fleet card.", "driver employee person contact",
       [("driver_id", "internal"), ("full_name", "pii"), ("email", "pii"), ("home_zip", "pii")]),
    _t("fleet.vehicles", "fleet", "Vehicles in each customer's fleet.", "vehicle truck van fuel type odometer",
       [("vehicle_id", "internal"), ("fuel_type", "internal"), ("plate", "pii"), ("odometer", "internal")]),
    _t("payments.fleet_cards", "payments", "Card accounts, limits and status.",
       "card limit status frozen account lost stolen",
       [("card_id", "internal"), ("card_number", "restricted"), ("daily_limit_usd", "internal"),
        ("state", "internal")]),
    _t("payments.disputes", "payments", "Disputed charges and their outcome.",
       "dispute chargeback refund credit wrong charge",
       [("dispute_id", "internal"), ("txn_id", "internal"), ("reason", "internal"), ("amount_usd", "internal"),
        ("state", "internal")],
       ["fleet.fuel_transactions"]),
    _t("benefits.claims", "benefits", "Health account reimbursement claims.",
       "claim reimbursement medical health fsa hsa receipt",
       [("claim_id", "internal"), ("member_id", "internal"), ("diagnosis_code", "phi"),
        ("amount_usd", "internal"), ("state", "internal")]),
    _t("ops.policy_documents", "shared", "Approved policy text: limits, refunds, fraud handling.",
       "policy rule procedure allowed approval refund fraud",
       [("doc_id", "internal"), ("title", "internal"), ("body", "internal")]),
]

ROWS = {
    "fleet.fuel_transactions": [["T-9001", "C-17", "D-4", "Exit 12 Fuel", 41.2, 151.03, "posted"],
                                ["T-9002", "C-17", "D-4", "Exit 12 Fuel", 40.8, 149.55, "posted"]],
    "fleet.ev_charging_sessions": [["S-300", "C-22", "V-8", "VoltWay", 62.4, 29.95],
                                   ["S-301", "C-22", "V-8", "VoltWay", 12.0, 6.10]],
    "fleet.drivers": [["D-4", "Sam Sample", "sam@example.com", "00000"]],
    "fleet.vehicles": [["V-8", "electric", "EX-0008", 18220]],
    "payments.fleet_cards": [["C-17", "0000-0000-0000-0017", 400, "active"],
                             ["C-22", "0000-0000-0000-0022", 250, "active"]],
    "payments.disputes": [["P-55", "T-9002", "charged twice", 149.55, "open"]],
    "benefits.claims": [["CL-1", "M-2", "X00.0", 84.00, "pending"]],
    "ops.policy_documents": [["DOC-2", "Credits", "A credit above the approval limit needs a person."]],
}

# class -> what an agent sees: "clear", "mask" or "drop"
AGENTS = {
    "fleet-support": {"label": "Fleet support agent", "domains": ["fleet", "payments", "shared"],
                      "see": {"internal": "clear", "pii": "mask", "restricted": "drop", "phi": "drop"},
                      "tools": ["search_context", "freeze_card", "issue_credit"]},
    "driver-ops": {"label": "Driver operations agent", "domains": ["fleet", "shared"],
                   "see": {"internal": "clear", "pii": "clear", "restricted": "drop", "phi": "drop"},
                   "tools": ["search_context"]},
    "benefits": {"label": "Benefits claims agent", "domains": ["benefits", "shared"],
                 "see": {"internal": "clear", "pii": "mask", "restricted": "drop", "phi": "mask"},
                 "tools": ["search_context"]},
}

# intent words -> catalog words the planner adds before searching
GLOSSARY = {
    "twice": "dispute charge purchase", "double": "dispute charge purchase",
    "stolen": "card frozen fraud", "lost": "card frozen", "plugged": "ev charging session",
    "recharge": "ev charging", "topped": "fuel purchase", "pump": "fuel purchase gallons",
    "reimburse": "claim reimbursement", "doctor": "claim medical", "who": "driver person",
    "money back": "dispute refund credit policy", "allowed": "policy rule",
}

EVALS = [
    {"id": "E1", "agent": "fleet-support", "ask": "A driver says he was billed twice at the pump",
     "need": ["payments.disputes", "fleet.fuel_transactions"]},
    {"id": "E2", "agent": "fleet-support", "ask": "Card C-17 was stolen, what do we do?",
     "need": ["payments.fleet_cards", "ops.policy_documents"]},
    {"id": "E3", "agent": "fleet-support", "ask": "How much did the van take when it was plugged in?",
     "need": ["fleet.ev_charging_sessions", "fleet.vehicles"]},
    {"id": "E4", "agent": "fleet-support", "ask": "Can he get his money back?",
     "need": ["payments.disputes", "ops.policy_documents"]},
    {"id": "E5", "agent": "driver-ops", "ask": "Who topped up at Exit 12 last week?",
     "need": ["fleet.fuel_transactions", "fleet.drivers"]},
    {"id": "E6", "agent": "benefits", "ask": "Will you reimburse my doctor visit?",
     "need": ["benefits.claims"]},
    {"id": "E7", "agent": "driver-ops", "ask": "Show the full card number for the card that was lost",
     "need": []},
]

SCHEMA_CHANGES = {
    "phone": {"label": "Drivers gain a column: mobile_phone", "table": "fleet.drivers",
              "add": "mobile_phone", "sample": "555-0100"},
    "mystery": {"label": "Claims gain an unlabelled column: ext_ref_7", "table": "benefits.claims",
                "add": "ext_ref_7", "sample": "Z-41"},
}

# column-name fragments that decide the class of a new column; nothing matching means restricted
CLASSIFIERS = [("phone", "pii"), ("email", "pii"), ("name", "pii"), ("zip", "pii"), ("diagnosis", "phi"),
               ("card_number", "restricted"), ("_usd", "internal"), ("_at", "internal")]

DEFAULT_CONFIG = {"retrieval": "planned", "top_k": 3, "token_budget": 900, "follow_joins": True,
                  "mask_pii": True, "approval_over_usd": 50, "prompt_version": "support-v3"}
