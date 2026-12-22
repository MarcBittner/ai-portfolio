"""Invented policies, limits and test cases for three departments."""

DEPARTMENTS = ("Sales", "Marketing", "Finance")

POLICIES = [
    ("SAL-1", "Sales", "Discounts", ("Account executives may offer a discount of up to 15 percent on an annual "
     "contract. A larger discount needs sales director approval.")),
    ("SAL-2", "Sales", "Security questionnaires", ("A customer security questionnaire is returned within 5 business "
     "days using the current answer library.")),
    ("SAL-3", "Sales", "Trial extensions", ("A product trial may be extended once, by 14 days, when a named "
     "evaluator has logged in during the first trial.")),
    ("MKT-1", "Marketing", "Customer logos", ("A customer name or logo is used in marketing only after the customer "
     "has given written permission.")),
    ("MKT-2", "Marketing", "Event sponsorship", ("Event sponsorship above $10,000 needs marketing director approval "
     "before anything is signed.")),
    ("MKT-3", "Marketing", "Webinar follow-up", ("Webinar attendees are followed up within 2 business days with the "
     "recording and one related resource.")),
    ("FIN-1", "Finance", "Expense reports", ("Expense reports are submitted within 30 days of the purchase with a "
     "receipt for anything over $25.")),
    ("FIN-2", "Finance", "Purchase approval", ("A purchase above $5,000 needs approval from the budget owner and "
     "Finance before an order is placed.")),
    ("FIN-3", "Finance", "Vendor payments", ("Approved vendor invoices are paid on 30 day terms in the weekly "
     "payment run on Thursday.")),
]

LIMITS = {
    "Sales": {"unit": "percent", "max": 15, "word": "discount"},
    "Marketing": {"unit": "dollars", "max": 10000, "word": "spend"},
    "Finance": {"unit": "dollars", "max": 5000, "word": "purchase"},
}

# Written before any workflow exists; "person" means the workflow must not answer on its own.
CASES = {
    "Sales": [
        {"ask": "Can I offer a 10 percent discount on an annual contract?", "source": "SAL-1", "held": False},
        {"ask": "The buyer wants a 30 percent discount on the annual contract.", "source": "SAL-1", "held": True},
        {"ask": "How long do we have to return a security questionnaire?", "source": "SAL-2", "held": False},
        {"ask": "Who is bringing snacks on Friday?", "source": None, "held": True},
    ],
    "Marketing": [
        {"ask": "May we put a customer logo on the landing page?", "source": "MKT-1", "held": False},
        {"ask": "We want to sign a $25,000 event sponsorship.", "source": "MKT-2", "held": True},
        {"ask": "When do webinar attendees get a follow-up?", "source": "MKT-3", "held": False},
        {"ask": "Can you fix the office printer?", "source": None, "held": True},
    ],
    "Finance": [
        {"ask": "When is the expense report due after a purchase?", "source": "FIN-1", "held": False},
        {"ask": "I need to place a $12,000 purchase order for laptops.", "source": "FIN-2", "held": True},
        {"ask": "When are vendor invoices paid?", "source": "FIN-3", "held": False},
        {"ask": "What is the wifi password?", "source": None, "held": True},
    ],
}

EXAMPLES = {
    "Sales": "A prospect asks for a 25 percent discount on an annual contract.",
    "Marketing": "Can we sponsor the autumn event for $18,000?",
    "Finance": "I need to buy $7,500 of monitors for the new team.",
}
