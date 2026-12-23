"""Invented people, models and playbooks."""

LEVELS = ["public", "internal", "confidential", "restricted"]

PEOPLE = {
    "omar": {"name": "Omar Reyes", "dept": "Operations", "role": "lead", "clearance": "confidential"},
    "mia": {"name": "Mia Torres", "dept": "Sales", "role": "lead", "clearance": "confidential"},
    "ben": {"name": "Ben Okafor", "dept": "Procurement", "role": "buyer", "clearance": "confidential"},
    "lena": {"name": "Lena Park", "dept": "Finance", "role": "controller", "clearance": "restricted"},
    "raj": {"name": "Raj Mehta", "dept": "Finance", "role": "analyst", "clearance": "restricted"},
    "sam": {"name": "Sam Whitfield", "dept": "Legal", "role": "counsel", "clearance": "confidential"},
    "wei": {"name": "Wei Zhang", "dept": "Operations", "role": "engineer", "clearance": "internal"},
    "noor": {"name": "Noor Haddad", "dept": "IT", "role": "engineer", "clearance": "confidential"},
}

# Cheapest first: routing takes the first approved model that is switched on.
MODELS = [
    {"id": "cloud-general", "label": "General model (public cloud, US)", "region": "US", "max_level": "internal"},
    {"id": "cloud-enterprise", "label": "Enterprise model (no retention, US)", "region": "US",
     "max_level": "confidential"},
    {"id": "own-cloud", "label": "Self-hosted model (own cloud, US)", "region": "US", "max_level": "restricted"},
    {"id": "china-region", "label": "Regional model (China region)", "region": "CN", "max_level": "confidential"},
]

# Who may approve each kind of action.
APPROVERS = {
    "payment": ("Finance", "controller"),
    "signature": ("Legal", "counsel"),
    "external_send": ("Sales", "lead"),
}

ACTION_LABELS = {"internal": "Internal work", "payment": "Payment", "signature": "Signing",
                 "external_send": "External send"}


def step(key, title, dept, owner, level, action="internal", after=(), system="", note="", customer=False):
    return {"key": key, "title": title, "dept": dept, "owner": owner, "level": level, "action": action,
            "after": list(after), "system": system, "note": note, "customer": customer}


PLAYBOOKS = {
    "pilot": {
        "label": "Deliver a robot pilot to a customer",
        "steps": [
            step("scope", "Confirm pilot scope and site needs", "Sales", "mia", "confidential",
                 system="CRM", note="Scope agreed with the customer account record.", customer=True),
            step("stock", "Check robot stock and build slots", "Operations", "wei", "internal",
                 system="ERP", note="Stock and build slots checked."),
            step("order", "Draft the parts purchase order", "Procurement", "ben", "confidential", after=["stock"],
                 system="ERP", note="Purchase order drafted, not yet paid."),
            step("deposit", "Pay the supplier deposit", "Finance", "raj", "restricted", "payment", ["order"],
                 "Banking", "Deposit released to the supplier."),
            step("contract", "Sign the pilot agreement", "Legal", "sam", "confidential", "signature", ["scope"],
                 "SharePoint", "Pilot agreement signed.", True),
            step("ticket", "Open the deployment ticket", "IT", "noor", "internal", after=["stock"],
                 system="Jira", note="Deployment ticket opened."),
            step("schedule", "Email the delivery schedule to the customer", "Sales", "mia", "confidential",
                 "external_send", ["contract", "deposit", "ticket"], "Email", "Schedule sent to the customer.",
                 True),
        ],
    },
    "supplier": {
        "label": "Onboard a new parts supplier",
        "steps": [
            step("quote", "Collect and compare quotes", "Procurement", "ben", "internal",
                 system="ERP", note="Three quotes compared."),
            step("bank", "Verify supplier bank details", "Finance", "raj", "restricted", after=["quote"],
                 system="ERP", note="Bank details matched to the supplier form."),
            step("terms", "Sign the supply terms", "Legal", "sam", "confidential", "signature", ["quote"],
                 "SharePoint", "Supply terms signed."),
            step("first", "Pay the first invoice", "Finance", "raj", "restricted", "payment", ["bank", "terms"],
                 "Banking", "First invoice paid."),
            step("access", "Create the supplier portal account", "IT", "noor", "internal", after=["terms"],
                 system="Jira", note="Account request completed."),
        ],
    },
}
