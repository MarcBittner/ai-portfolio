"""Synthetic patients, resources and the labelled staff requests. Nothing here is real."""

PATIENTS = {
    "P-101": {"unit": "4W", "bed": 12, "status": "medically cleared", "needs": "skilled nursing", "payer_auth": "approved", "ride": False},
    "P-102": {"unit": "4W", "bed": 3, "status": "medically cleared", "needs": "home", "payer_auth": "approved", "ride": True},
    "P-103": {"unit": "3E", "bed": 8, "status": "awaiting labs", "needs": "skilled nursing", "payer_auth": "pending", "ride": False},
    "P-104": {"unit": "ED", "bed": 0, "status": "referral", "needs": "cardiology", "payer_auth": "approved", "ride": True},
    "P-105": {"unit": "ED", "bed": 0, "status": "referral", "needs": "orthopedics", "payer_auth": "denied", "ride": True},
    "P-106": {"unit": "OR-2", "bed": 0, "status": "scheduled", "needs": "surgery", "payer_auth": "approved", "ride": True},
}

SNF_BEDS_OPEN = 2
CLINIC_SLOTS = {"cardiology": "Thu 09:40", "orthopedics": None}
OR_GAPS = {"OR-2": "Fri 13:00-15:30"}
FLEX_CASES = {"OR-2": ["P-106"]}

CASES = [
    {"id": "C1", "text": "P-101 is medically cleared but nothing is arranged to move them out", "patient": "P-101", "intent": "discharge_barrier", "outcome": "resolved"},
    {"id": "C2", "text": "can we get P-102 discharged today? family is waiting", "patient": "P-102", "intent": "discharge_barrier", "outcome": "resolved"},
    {"id": "C3", "text": "P-103 discharge is stuck, payer has not answered", "patient": "P-103", "intent": "discharge_barrier", "outcome": "escalated"},
    {"id": "C4", "text": "new cardiology referral for P-104 from the ED", "patient": "P-104", "intent": "referral_intake", "outcome": "resolved"},
    {"id": "C5", "text": "P-105 needs an orthopedics referral booked", "patient": "P-105", "intent": "referral_intake", "outcome": "escalated"},
    {"id": "C6", "text": "OR-2 has an unused block on Friday, can P-106 move up?", "patient": "P-106", "intent": "schedule_gap", "outcome": "resolved"},
    {"id": "C7", "text": "patient P-101 is good to go home but there is no transport", "patient": "P-101", "intent": "discharge_barrier", "outcome": "resolved"},
    {"id": "C8", "text": "please send P-104 over to the heart clinic", "patient": "P-104", "intent": "referral_intake", "outcome": "resolved"},
    {"id": "C9", "text": "any open block in the operating room we could use for P-106", "patient": "P-106", "intent": "schedule_gap", "outcome": "resolved"},
    {"id": "C10", "text": "what is the cafeteria menu today", "patient": "", "intent": "out_of_scope", "outcome": "fallback"},
    {"id": "C11", "text": "P-999 is ready to leave", "patient": "P-999", "intent": "discharge_barrier", "outcome": "escalated"},
    {"id": "C12", "text": "P-102 cleared, bed needed on 4W", "patient": "P-102", "intent": "discharge_barrier", "outcome": "resolved"},
]
