"""Invented applicants. Dates are counted back from today, so the samples stay fresh."""

from datetime import date, timedelta

PEOPLE = {"filer": "the filer", "examiner-a": "Examiner A", "examiner-b": "Examiner B", "support": "Support"}


def say(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def statement(entity, signer, title, tax_number, signed: date, expires: date) -> str:
    return f"""AUTHENTICATION STATEMENT

I, {signer}, am {title} of {entity}.
I ask for filing access for the applicant and take responsibility for its use.
Tax number on file: {tax_number}

Signed: {signer}
Date signed: {say(signed)}

NOTARY
Subscribed and sworn before me on {say(signed)}.
Notary public, commission expires: {say(expires)}
"""


def applications(today: date) -> list[dict]:
    def ago(days):
        return today - timedelta(days=days)

    def one(entity, signer, title, tax, signed, expires, sent, form_entity=None, **more):
        return {
            "form": {"entity": form_entity or entity, "signer": signer, "tax_number": tax},
            "document": statement(entity, signer, title, tax, signed, expires),
            "submitted_on": sent.isoformat(),
            **more,
        }

    later = today + timedelta(days=700)
    return [
        one("Harbor Point Fund Services LLC", "Dana Whitfield", "Managing Member", "84-2917365", ago(9), later, ago(2)),
        one("Larkspur Municipal Advisors Inc", "Omar Haddad", "President", "36-4408127", ago(12), later, ago(3)),
        one("Cedar Row Capital Partners LP", "Ines Moreau", "General Partner", "27-5561904", ago(20), later, ago(4),
            form_entity="Cedar Row Capital Partners"),
        one("Osprey Trust Company", "Grant Ellery", "Trustee", "52-7730418", ago(15), ago(40), ago(5)),
        one("Bluestem Pension Fund", "Ruth Okafor", "Treasurer", "48-1093356", ago(30), later, ago(6), fault="storage_down"),
        one("Quarry Lane Securities LLC", "Pavel Novak", "Managing Member", "61-3345872", ago(25), later, ago(8), approve=True),
    ]  # fmt: skip


def spoil(text: str, today: date) -> str:
    """The document a hurried filer sends next: signed again today by somebody else."""
    signer = next((line.removeprefix("Signed: ") for line in text.splitlines() if line.startswith("Signed: ")), None)
    other = "Robin Achterberg" if signer != "Robin Achterberg" else "Casey Lindqvist"
    out = []
    for line in text.splitlines():
        if line.startswith("Signed: "):
            line = f"Signed: {other}"
        if line.startswith("Date signed: "):
            line = f"Date signed: {say(today)}"
        out.append(line)
    return "\n".join(out) + "\n"
