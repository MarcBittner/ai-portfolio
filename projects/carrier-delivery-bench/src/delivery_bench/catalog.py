"""What a carrier can ask for, and how a sales note becomes requirements. Rules, not a model: same note, same result."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    code: str
    title: str
    pattern: str
    skill: str
    hours: int
    acceptance: str
    question: str
    answers: tuple[tuple[str, float], ...]
    steps: tuple[tuple[str, float], ...] = ()


CATALOG = (
    Item("line_of_business", "New line of business: products, coverages and rating", r"commercial auto|new line|bop\b|dwelling fire|umbrella",
         "rating", 110, "Sample risks quoted on the platform match the carrier's rating worksheet to the cent.",
         "How many coverage forms are in the first release?", (("Up to 10", 0.8), ("11 to 25", 1.0), ("More than 25", 1.4)),
         (("rate_tables", 0.45), ("regression", 0.2))),
    Item("state_rollout", "Add a state: filed rates, forms and rules", r"\bstates?\b|texas|ohio|iowa|georgia",
         "rating", 50, "Every filed rate and form for the state is selected by effective date, new business and renewal.",
         "Is the state filing approved?", (("Approved", 0.9), ("Filed, not approved", 1.2), ("Not filed yet", 1.4)),
         (("rate_tables", 0.5), ("regression", 0.2))),
    Item("conversion", "Convert in-force policies from the legacy system", r"convert|conversion|migrat|legacy|old system",
         "conversion", 120, "Converted premium and policy counts reconcile to the legacy system before cutover.",
         "How many in-force policies move over?", (("Under 10,000", 0.7), ("10,000 to 50,000", 1.0), ("Over 50,000", 1.4)),
         (("mapping", 0.45), ("environment", 0.1), ("regression", 0.15))),
    Item("billing", "Billing: payment plans, fees and cancellation for non-pay", r"billing|installment|payment plan|autopay|monthly pay",
         "billing", 60, "A policy on each plan invoices, takes payment, lapses and reinstates on the dates the carrier expects.",
         "How many payment plans?", (("1 to 3", 0.8), ("4 to 8", 1.0), ("More than 8", 1.3)),
         (("environment", 0.15), ("regression", 0.25))),
    Item("claims_intake", "Claims: first notice of loss intake", r"claim|first notice|fnol|loss report",
         "claims", 70, "A reported loss opens a claim on the right policy term, with reserve and adjuster assigned.",
         "Where do loss reports come from?", (("Agents in the portal", 0.7), ("One outside vendor", 1.0), ("Several vendors", 1.4)),
         (("environment", 0.15), ("regression", 0.2))),
    Item("agent_portal", "Agent portal: quote and bind", r"agent portal|agents? (can |to )?(quote|bind)|quote and bind|portal",
         "portal", 55, "An agent quotes, binds and prints documents without staff help; referral rules stop what must be reviewed.",
         "Do agents bind without underwriter review?", (("Within set rules", 1.0), ("Always reviewed", 0.8), ("Not decided", 1.3)),
         (("regression", 0.2),)),
    Item("payments", "Payment processor integration", r"payment processor|card payments|ach\b|lockbox",
         "integrations", 45, "Card and bank payments post to the right account once, including retries and returns.",
         "Is the processor one the platform already supports?", (("Already supported", 0.4), ("New processor", 1.0), ("Not chosen", 1.2)),
         (("environment", 0.25), ("regression", 0.2))),
    Item("reporting", "Data feed for reporting and analytics", r"report|analytics|data feed|warehouse|dashboard",
         "integrations", 40, "A nightly feed reconciles written premium and paid loss with the platform totals.",
         "Who reads the data?", (("Standard reports", 0.6), ("Carrier's warehouse", 1.0), ("Bureau and warehouse", 1.3)),
         (("mapping", 0.3), ("environment", 0.15))),
)
BY_CODE = {item.code: item for item in CATALOG}


def extract(note: str) -> list[tuple[str, str]]:
    """(catalog code, the sentence that asked for it), in catalog order."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", note) if s.strip()]
    found = []
    for item in CATALOG:
        match = next((s for s in sentences if re.search(item.pattern, s, re.I)), None)
        if match:
            found.append((item.code, match))
    return found


def estimate(code: str, answer: str | None, automated: dict[str, int]) -> int:
    """Hours to plan for. An open question is planned at its worst answer."""
    item = BY_CODE[code]
    factors = dict(item.answers)
    hours = item.hours * factors.get(answer, max(factors.values()))
    saved = sum(share * automated.get(step, 0) / 100 for step, share in item.steps)
    return round(hours * (1 - saved))
