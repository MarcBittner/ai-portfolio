"""Two invented pursuits."""
from .models import Deal, Step


def s(id, name, volume, minutes, consequence, access, labelled, acc, *keywords):
    return Step(id=id, name=name, volume=volume, minutes=minutes, consequence=consequence, access=access,
                labelled=labelled, spike_accuracy=acc, keywords=list(keywords))


UTILITY = Deal(
    title="Power utility: agent for supplier invoices on hold (cloud ERP)",
    fee=120_000, team=3, day_cost=900, hourly_rate=55,
    sow="\n".join([
        "The agent will resolve 90% of invoice holds without human involvement.",
        "The solution will release holds and pay suppliers automatically.",
        "Matching of invoices to purchase orders and receipts will be 99% accurate.",
        "The agent integrates with all client systems, including the plant maintenance work order system.",
        "The solution will be live in 8 weeks.",
        "We guarantee a 40% reduction in accounts payable handling cost.",
        "The team will handle any additional exception types as needed.",
        "The client will provide a product owner for two hours a week.",
    ]),
    steps=[
        s("read", "Read the invoice and hold reason", 2400, 4, "reversible", "api", 320, 0.98, "read", "extract"),
        s("match", "Match invoice to order and receipt", 2400, 9, "costly", "api", 140, 0.97,
          "match", "purchase order", "receipt"),
        s("chase", "Chase a missing receipt by email", 700, 12, "reversible", "screen", 35, 0.92,
          "chase", "email", "buyer"),
        s("release", "Release the hold and pay", 1900, 3, "irreversible", "api", 60, 0.97, "release", "pay "),
        s("order", "Update the maintenance work order", 400, 6, "costly", "none", 0, 0.90,
          "work order", "maintenance"),
    ],
)

HEALTH = Deal(
    title="Health plan: intake agent for prior authorization requests (CRM)",
    fee=110_000, team=3, day_cost=900, hourly_rate=48,
    sow="\n".join([
        "The agent reads each faxed request and fills the case record without manual entry.",
        "Extraction of request fields will be 95% accurate.",
        "The agent routes the case to a nurse reviewer, and the nurse decides.",
        "The solution integrates with the case management CRM.",
        "The client will provide labelled requests and a test environment.",
        "Acceptance is a test run on requests held back from the build.",
    ]),
    steps=[
        s("fax", "Extract fields from the faxed request", 3000, 8, "reversible", "api", 600, 0.98,
          "read", "extract", "fax", "entry"),
        s("route", "Route the case to a reviewer", 3000, 3, "reversible", "api", 250, 0.99, "route"),
    ],
)

SAMPLES = {"utility": UTILITY, "health": HEALTH}
