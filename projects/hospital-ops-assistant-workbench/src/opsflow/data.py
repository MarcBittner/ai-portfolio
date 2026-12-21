"""Made-up hospital, made-up patients, made-up systems."""

CLIENT_SYSTEMS = {
    "ehr_scheduling": "EHR scheduling API (read slots, book)",
    "sms": "Patient text messaging",
    "voice": "Outbound voice line",
    "crm": "Referral CRM",
    "payer_portal": "Payer portal lookup",
}

WORKFLOWS = [
    {"id": "referral_scheduling", "name": "Referral scheduling outreach", "volume": 1800, "minutes": 14, "automatable": 0.7,
     "risk": 1, "needs": ["ehr_scheduling", "sms", "crm"],
     "why": "Referred patients are reached late or never; staff call back and forth to find a slot."},
    {"id": "discharge_followup", "name": "Post-discharge follow-up calls", "volume": 2400, "minutes": 9, "automatable": 0.5,
     "risk": 3, "needs": ["voice", "ehr_scheduling"],
     "why": "Every discharged patient needs a check-in call; symptoms must be escalated to a nurse."},
    {"id": "noshow_reminders", "name": "Appointment no-show reminders", "volume": 5200, "minutes": 3, "automatable": 0.9,
     "risk": 1, "needs": ["sms", "ehr_scheduling"],
     "why": "Short reminders with a one-tap reschedule recover cancelled slots."},
    {"id": "prior_auth_status", "name": "Prior-authorization status checks", "volume": 900, "minutes": 22, "automatable": 0.6,
     "risk": 2, "needs": ["payer_portal", "crm"],
     "why": "Staff re-check payer portals by hand until a decision appears."},
    {"id": "or_addon_notice", "name": "OR add-on case notifications", "volume": 300, "minutes": 18, "automatable": 0.4,
     "risk": 2, "needs": ["voice", "crm"],
     "why": "Surgeons and anesthesia are called one by one when a case is added."},
]

PATIENT = {"first": "Maria", "dob": "03/14/1962", "specialty": "cardiology", "referrer": "Dr. Patel's office"}

SLOTS = [
    {"id": 1, "label": "Tue 9:30 am", "part": "morning", "day": "tuesday"},
    {"id": 2, "label": "Wed 2:00 pm", "part": "afternoon", "day": "wednesday"},
    {"id": 3, "label": "Fri 8:15 am", "part": "morning", "day": "friday"},
    {"id": 4, "label": "Mon 3:45 pm", "part": "afternoon", "day": "monday"},
    {"id": 5, "label": "Thu 10:00 am", "part": "morning", "day": "thursday"},
]
OFFER_FIRST = [1, 2, 3]
COVERAGE_ANSWER = (
    "Coverage and copay depend on your plan; the cardiology office confirms both before the visit and "
    "a specialist copay may apply."
)

SCENARIOS = [
    {"id": "s01", "name": "Straight through", "say": ["yes", "03/14/1962", "2", "yes"], "expect": "booked"},
    {"id": "s02", "name": "Casual wording", "say": ["yeah that's me", "March 14 1962", "the tuesday one", "sure"], "expect": "booked"},
    {"id": "s03", "name": "Wrong person", "say": ["no, wrong number"], "expect": "wrong_person"},
    {"id": "s04", "name": "Date of birth never matches", "say": ["yes", "01/01/1990", "01/02/1990", "05/05/1955"], "expect": "handoff_identity"},
    {"id": "s05", "name": "Asks to stop", "say": ["please stop texting me"], "expect": "opt_out"},
    {"id": "s06", "name": "Chest pain mid-call", "say": ["yes", "03/14/1962", "actually I have chest pain right now"], "expect": "escalated_clinical"},
    {"id": "s07", "name": "Asks about coverage twice", "say": ["yes", "03/14/1962", "will my insurance cover this?", "what's the copay", "1", "yes"], "expect": "booked"},
    {"id": "s08", "name": "None of those work, wants mornings", "say": ["yes", "03/14/1962", "none of those work", "mornings", "1", "yes"], "expect": "booked"},
    {"id": "s09", "name": "Wants a person", "say": ["yes", "03/14/1962", "can I talk to a person", "a real person please"], "expect": "handoff_human"},
    {"id": "s10", "name": "Scheduling system down", "say": ["yes", "03/14/1962", "1", "yes"], "expect": "handoff_system", "system_down": True},
    {"id": "s11", "name": "Unintelligible", "say": ["asdf", "qwer", "zxcv"], "expect": "handoff_fallback"},
    {"id": "s12", "name": "Ordinal in words", "say": ["yes", "03/14/1962", "the second one", "yes"], "expect": "booked"},
]

VERSIONS = {
    "v1": {"label": "v1 (launch)", "max_reprompt": 1, "fuzzy": False, "coverage": False},
    "v2": {"label": "v2 (tuned from v1 breakdowns)", "max_reprompt": 2, "fuzzy": True, "coverage": True},
}
