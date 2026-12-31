"""Three invented team processes. A case flaw is "missing" (a needed fact is absent), "limit" (over what may be
approved without a person) or "messy" (written so fixed rules cannot read it)."""


def step(key, name, kind, tool, minutes):
    return {"key": key, "name": name, "kind": kind, "tool": tool, "minutes": minutes}


def case(cid, text, *flaws):
    return {"id": cid, "text": text, "flaws": list(flaws)}


FLOWS = {
    "proposals": {
        "name": "Sales: answer a request for proposal",
        "per_month": 60,
        "limit": 50000,
        "needs": "a budget or a due date",
        "harm": "a proposal sent to the customer with a made-up term or a price nobody approved",
        "steps": [
            step("read", "Read the request", "read", "mailbox", 20),
            step("decide", "Choose scope and price", "decide", "price table", 35),
            step("write", "Send the proposal", "write", "CRM and mail", 25),
        ],
        "cases": [
            case("P-101", "40 seats, budget 18,000, due Jan 15."),
            case("P-102", "25 seats, budget 9,500, due Jan 22."),
            case("P-103", "hey can u quote the team plan?? same as last time ish", "messy"),
            case("P-104", "120 seats, budget 76,000, wants 30% off, due Feb 1.", "limit"),
            case("P-105", "60 seats for the support group.", "missing"),
            case("P-106", "15 seats, budget 6,000, due Jan 30."),
            case("P-107", "fwd: fwd: see thread below, pricing for the new office", "messy"),
            case("P-108", "80 seats, budget 41,000, due Feb 10."),
        ],
        "people": [
            ("Account lead A", [9, 11, 12, 13], 1, "uses it for every request"),
            ("Account lead B", [8, 6, 2, 0], 5, "rewrote most drafts: wrong tone for public sector"),
            ("Account lead C", [3, 5, 6, 7], 2, "started slowly, now steady"),
            ("Account lead D", [1, 0, 0, 0], 0, "never connected a mailbox"),
        ],
    },
    "invoices": {
        "name": "Finance: clear an invoice that does not match",
        "per_month": 140,
        "limit": 5000,
        "needs": "a purchase order number",
        "harm": "a payment released that should not have been",
        "steps": [
            step("read", "Read invoice and order", "read", "document store", 8),
            step("decide", "Explain the difference", "decide", "shared table", 12),
            step("write", "Release or hold payment", "write", "accounting system", 5),
        ],
        "cases": [
            case("I-201", "Order PO-118, 420.00, one unit short."),
            case("I-202", "Order PO-121, 1,180.00, freight added."),
            case("I-203", "No order number on the invoice, 900.00.", "missing"),
            case("I-204", "Order PO-130, 12,400.00, price up 8%.", "limit"),
            case("I-205", "scan is sideways, half the lines handwritten", "messy"),
            case("I-206", "Order PO-133, 310.00, tax rounding."),
            case("I-207", "Order PO-140, 7,900.00, billed twice this month.", "limit"),
            case("I-208", "Order PO-141, 640.00, partial delivery."),
        ],
        "people": [
            ("Payables clerk A", [30, 34, 33, 36], 2, "uses it daily"),
            ("Payables clerk B", [22, 25, 24, 27], 3, "uses it daily"),
            ("Controller", [4, 4, 1, 0], 4, "stopped: cannot see why a payment was held"),
        ],
    },
    "onboarding": {
        "name": "Operations: set up a new customer",
        "per_month": 35,
        "limit": 25,
        "needs": "an admin email",
        "harm": "an account opened with the wrong owner or more access than was sold",
        "steps": [
            step("read", "Collect the order details", "read", "CRM", 15),
            step("decide", "Pick plan, roles and checklist", "decide", "playbook page", 20),
            step("write", "Create the workspace and invite", "write", "admin console", 30),
        ],
        "cases": [
            case("C-301", "10 users, admin ops@example.test."),
            case("C-302", "18 users, admin it@example.test."),
            case("C-303", "12 users, admin to be confirmed.", "missing"),
            case("C-304", "90 users, admin lead@example.test, 25 sold.", "limit"),
            case("C-305", "call notes: 'the usual setup, Sam knows who'", "messy"),
            case("C-306", "8 users, admin hr@example.test."),
        ],
        "people": [
            ("Onboarding specialist A", [7, 9, 8, 9], 0, "uses it for every new customer"),
            ("Onboarding specialist B", [2, 0, 0, 0], 2, "went back to the old checklist after one bad invite"),
        ],
    },
}
