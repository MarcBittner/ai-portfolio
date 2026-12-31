"""Invented utilities, modules, assumptions and approved facts. Nothing here describes a real company."""

ACCOUNTS = {
    "north": {"name": "Northfield Power", "meters": 640_000, "owned": ["bill"], "goal": "Cut the summer evening peak",
              "ev_share": 0.11, "ac_share": 0.62, "high_use_share": 0.18, "calls": 410_000},
    "lake": {"name": "Lakeshore Energy", "meters": 1_150_000, "owned": ["ee"], "goal": "Lower call centre cost",
             "ev_share": 0.06, "ac_share": 0.44, "high_use_share": 0.15, "calls": 980_000},
    "mesa": {"name": "Mesa Valley Electric", "meters": 290_000, "owned": [], "goal": "Plan for fast EV growth",
             "ev_share": 0.19, "ac_share": 0.81, "high_use_share": 0.24, "calls": 150_000},
    "river": {"name": "River County Cooperative", "meters": 85_000, "owned": ["ev"], "goal": "Meet the savings target",
              "ev_share": 0.04, "ac_share": 0.53, "high_use_share": 0.21, "calls": 38_000},
}

MODULES = {
    "ev": {"name": "EV charging detection", "price": 0.55, "setup": 90_000, "adoption": 20, "unit": "MW off peak",
           "how": "Finds homes that charge an electric car from meter data and invites them to charge off peak."},
    "peak": {"name": "Demand response targeting", "price": 0.45, "setup": 70_000, "adoption": 8, "unit": "MW off peak",
             "how": "Picks the homes with the most air conditioning load at peak and invites them to the programme."},
    "bill": {"name": "High-bill explanations", "price": 0.30, "setup": 60_000, "adoption": 15, "unit": "calls avoided",
             "how": "Shows each customer which appliances drove the bill, before they call."},
    "ee": {"name": "Efficiency targeting", "price": 0.35, "setup": 50_000, "adoption": 6, "unit": "MWh saved",
           "how": "Sends efficiency offers to the high-use homes where they are likely to matter."},
}

KW_PER_EV = 1.2
KW_PER_AC = 0.8
KWH_PER_HOME = 600
VALUE_PER_KWH = 0.09
HIGH_BILL_SHARE = 0.3
COST_PER_CALL = 9.0
VALUE_PER_KW = 95

FACTS = [
    {"id": "F1", "keys": ["meter data", "data do you need", "interval"], "owner": "Solutions",
     "text": "The service reads interval meter data by daily file transfer. No device is installed in the home."},
    {"id": "F2", "keys": ["accura", "validate", "verify"], "owner": "Data science",
     "text": "Detection is checked in the pilot against a sample the utility already knows, before any wider use."},
    {"id": "F3", "keys": ["how long", "timeline", "implement"], "owner": "Delivery",
     "text": "A pilot on one region is planned first; the dates are agreed once data access is confirmed."},
    {"id": "F4", "keys": ["privacy", "personal data", "retention"], "owner": "Legal",
     "text": "The utility owns its data. Retention and deletion follow the utility's written instructions."},
    {"id": "F5", "keys": ["success", "measure", "report"], "owner": "Customer success",
     "text": "Success measures are agreed before the pilot and reported monthly against a baseline."},
]

QUESTIONS = [
    ("Q1", "What meter data do you need from us?"),
    ("Q2", "How do you validate detection accuracy?"),
    ("Q3", "What is your implementation timeline?"),
    ("Q4", "How do you handle privacy and data retention?"),
    ("Q5", "How will success be measured and reported?"),
    ("Q6", "List your current security certifications."),
    ("Q7", "Will you guarantee the peak reduction in the contract?"),
]
RFP_DUE = "14 days from today"
