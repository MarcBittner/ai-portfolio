"""The draft letter is filled in by code from facts that passed the check or that a person confirmed."""

from datetime import date

from claimtrace.check import Fact
from claimtrace.rules import Claim, cents, day_text, money

BY_PERSON = ("confirmed", "changed")


def _show(fact: Fact) -> str:
    value = fact.value
    if value[4:5] == "-":
        return day_text(date.fromisoformat(value))
    return money(cents(value))


def draft(names: dict, facts: dict[str, Fact], claim: Claim) -> str:
    used: list[str] = []

    def fact(name: str) -> str:
        used.append(name)
        return _show(facts[name])

    if "statement_sent" in facts:
        to, subject = names["issuer"], "Billing error: please credit the second charge"
        body = (f"Your statement sent {fact('statement_sent')} charges {fact('charge_first')} twice for one purchase. "
                f"My written notice reached you on {fact('notice_received')}, day {claim.days} of the "
                f"{claim.limit} that Regulation Z, 12 CFR 1026.13, allows.\n\n"
                f"Please credit {money(claim.amount)} and any interest or fees charged on it. I understand that you acknowledge "
                "a notice within 30 days and resolve it within two billing cycles, at most 90 days, and that I "
                "need not pay the disputed amount meanwhile.")
    elif claim.status == "owed":
        to, subject = names["landlord"], f"Security deposit for {names['unit']}"
        body = (f"I gave the keys back on {fact('keys_returned')}. Your list of deductions is dated "
                f"{fact('list_sent')}, day {claim.days}. California Civil Code 1950.5 allows {claim.limit} days.\n\n"
                f"I paid a deposit of {fact('deposit_paid')} and have received {fact('refunded')} back. "
                f"Please pay me the remaining {money(claim.amount)} within 14 days.")
    else:
        to, subject = names["landlord"], f"Receipts for {names['unit']}"
        body = (f"Your list of deductions is dated {fact('list_sent')} and charges {fact('cleaning_repairs')} for "
                "cleaning and repairs. No receipts came with it. California Civil Code 1950.5 requires them above "
                "$125.\n\nPlease send the receipts or invoices within 14 days, or return "
                f"{money(claim.disputed)}.")
    person = [n for n in used if facts[n].state in BY_PERSON]
    note = f"{len(used)} facts used: {len(used) - len(person)} checked against the page by code"
    note += f", {len(person)} confirmed by a person." if person else "."
    return (f"To: {to}\nFrom: {names['tenant']}\nSubject: {subject}\n\n{body}\n\n{names['tenant']}\n\n"
            f"--\nDraft, not sent. Not legal advice. {note}")
