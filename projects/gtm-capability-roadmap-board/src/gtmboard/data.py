"""Invented requests from invented go-to-market teams."""

STAGES = [
    ("Lead", "CRM"), ("Opportunity", "CRM"), ("Quote", "CPQ"), ("Contract", "CLM"),
    ("Order", "Billing"), ("Invoice", "Billing"), ("Cash", "ERP"),
]

FIELDS = ("id", "title", "team", "system", "stage", "value", "confidence", "strategic", "points", "sox", "standard",
          "need")

ROWS = [
    ("R01", "Block quotes above the discount limit without approval", "Finance", "CPQ", "Quote",
     180, 0.9, 4, 13, True, True, "stop a rep sending a discounted quote before the right person approves it"),
    ("R02", "Create the contract from the approved quote", "Sales", "CLM", "Contract",
     420, 0.8, 5, 21, False, True, "start a contract with the quoted products, prices and term already filled in"),
    ("R03", "Carry signed contract terms into the billing order", "Finance", "Billing", "Order",
     300, 0.9, 4, 21, True, False, "bill exactly what the customer signed without retyping the terms"),
    ("R04", "Renewal opportunities opened 120 days ahead", "Customer Experience", "CRM", "Opportunity",
     510, 0.7, 5, 8, False, True, "see every renewal early enough to act on it"),
    ("R05", "Route inbound leads by territory and product", "Marketing", "CRM", "Lead",
     160, 0.6, 3, 8, False, True, "get a new lead to the right seller within an hour"),
    ("R06", "AI summary of account history before a renewal call", "Customer Experience", "CRM", "Opportunity",
     140, 0.5, 4, 8, False, True, "prepare for a renewal call without reading a year of notes"),
    ("R07", "Custom quote layout builder", "Sales", "CPQ", "Quote",
     60, 0.5, 1, 21, False, True, "change how a quote document looks without filing a ticket"),
    ("R08", "AI first-pass review of customer contract edits", "Legal", "CLM", "Contract",
     240, 0.5, 4, 13, False, True, "see which customer edits break our standard terms"),
    ("R09", "Usage overage lines on invoices", "Finance", "Billing", "Invoice",
     380, 0.7, 4, 21, True, False, "invoice usage above the committed amount"),
    ("R10", "Collections status on the account page", "Sales", "CRM", "Cash",
     90, 0.8, 2, 5, False, True, "know an account is overdue before promising it a new discount"),
    ("R11", "Custom commission calculator inside the CRM", "Sales", "CRM", "Cash",
     120, 0.5, 2, 34, True, False, "see expected commission on an open deal"),
    ("R12", "Required loss reason on closed opportunities", "RevOps", "CRM", "Opportunity",
     70, 0.9, 3, 3, False, True, "learn why deals are lost in comparable terms"),
]


def requests() -> list[dict]:
    return [dict(zip(FIELDS, row)) for row in ROWS]
