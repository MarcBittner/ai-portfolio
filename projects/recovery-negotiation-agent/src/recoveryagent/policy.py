"""Policy constants (illustrative, modelled on consumer-contact rules; not legal advice)."""

WINDOW = (8, 21)
CALL_CAP_7D = 7
SLOTS = {"morning": 9, "midday": 12, "evening": 18}
CHANNELS = ("sms", "email", "call")

LUMP_FACTORS = (0.50, 0.60, 0.75, 0.90)
PLAN_TERMS = {3: 0.75, 6: 0.80, 12: 0.90, 24: 1.00, 36: 1.00}
HARDSHIP_PLAN = (36, 0.70)
LUMP_FLOOR = 0.50
PLAN_FLOOR = 0.70
MIN_MONTHLY = 25.0
AFFORDABLE_SHARE = 0.35
MONTHLY_DECAY = 0.03
MIN_ACCEPT_P = 0.08
REVIEW_BALANCE = 5000.0

DISCLOSURE = "This is an attempt to collect a debt and any information obtained will be used for that purpose."
