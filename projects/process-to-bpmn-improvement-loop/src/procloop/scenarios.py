"""Three synthetic processes. `truth` is what the simulated production system does; the miner never sees it."""

SCENARIOS = {
    "claims": {
        "title": "Insurance claim intake",
        "text": (
            "Customer submits a claim with photos.\n"
            "The system extracts the claim fields automatically.\n"
            "An AI agent classifies the damage severity.\n"
            "If severity is high, an adjuster inspects the vehicle; "
            "otherwise the system estimates the payout automatically.\n"
            "A fraud analyst reviews the claim.\n"
            "If the payout is above 5000, a manager approves the payout.\n"
            "The system sends the payout and notifies the customer."
        ),
        "gold": ["user", "service", "agent", "user", "service", "user", "user", "service"],
        "planted": ["escalation:fraud", "auto_approve:manager", "completeness:submits"],
        "truth": {
            "tasks": {
                "submits": {"work": 10, "wait": 0, "rework_p": 0.22, "rework_wait": 480},
                "extracts": {"work": 0.3, "wait": 0},
                "classifies": {"work": 0.5, "wait": 0},
                "adjuster": {"work": 45, "wait": 120},
                "estimates": {"work": 0.3, "wait": 0},
                "fraud": {"work": 12, "wait": 260},
                "manager": {"work": 6, "wait": 150, "approve": [0.99, 15000, 0.78]},
                "sends": {"work": 0.4, "wait": 0},
            },
            "branch": {"severity": 0.3},
        },
    },
    "loan": {
        "title": "Loan application onboarding",
        "text": (
            "Applicant submits an application with ID documents.\n"
            "The system checks the credit bureau automatically.\n"
            "An AI agent extracts and summarizes the income documents.\n"
            "If the requested amount is above 10000, a compliance officer completes enhanced due diligence.\n"
            "An underwriter reviews the application.\n"
            "If the underwriter approves, the system generates the offer letter; "
            "otherwise the system notifies the applicant.\n"
            "The system disburses the funds and notifies the applicant."
        ),
        "gold": ["user", "service", "agent", "user", "user", "service", "service", "service"],
        "planted": ["escalation:compliance", "escalation:underwriter", "auto_approve:underwriter"],
        "truth": {
            "tasks": {
                "submits": {"work": 15, "wait": 0},
                "credit": {"work": 0.4, "wait": 0},
                "extracts": {"work": 0.8, "wait": 0},
                "compliance": {"work": 60, "wait": 420},
                "underwriter": {"work": 20, "wait": 200, "approve": [0.995, 10000, 0.55]},
                "offer": {"work": 0.3, "wait": 0},
                "notifies": {"work": 0.3, "wait": 0},
                "disburses": {"work": 0.5, "wait": 0},
            },
            "branch": {"underwriter approves": 0.9},
        },
    },
    "expenses": {
        "title": "Expense reimbursement (control: nothing to fix)",
        "text": (
            "Employee submits an expense report.\n"
            "The system validates the receipts automatically.\n"
            "If the total is above 2000, a finance manager reviews the report.\n"
            "The system reimburses the employee."
        ),
        "gold": ["user", "service", "user", "service"],
        "planted": [],
        "truth": {
            "tasks": {
                "submits": {"work": 6, "wait": 0},
                "validates": {"work": 0.3, "wait": 0},
                "manager": {"work": 5, "wait": 25, "approve": [0.86, 10 ** 9, 0.86]},
                "reimburses": {"work": 0.3, "wait": 0},
            },
            "branch": {},
        },
    },
}

EXTRA_DEV = [
    {
        "text": (
            "Clerk enters the purchase order.\nThe system validates the vendor automatically.\n"
            "If the order is above 8000, a procurement manager approves the order.\n"
            "An AI model drafts the confirmation email."
        ),
        "gold": ["user", "service", "user", "agent"],
    },
    {
        "text": (
            "Patient requests an appointment.\nAn AI agent triages the symptoms.\n"
            "If the case is urgent, a nurse calls the patient; otherwise the system books a slot."
        ),
        "gold": ["user", "agent", "user", "service"],
    },
]
