"""Bank account numbers: one written form for each account, so that two spellings of it compare equal."""

import re


class AccountError(ValueError):
    """The reader can correct this; the message says how."""


def normalise(routing: str, number: str) -> str:
    routing = re.sub(r"[\s-]", "", str(routing or ""))[:40]
    number = re.sub(r"[\s-]", "", str(number or "")).upper()[:60]
    if not number:
        raise AccountError("Enter the account number or IBAN.")
    if not routing:
        if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}", number):
            raise AccountError("Without a routing number this must be an IBAN, for example GB82 WEST 1234 5698 7654 32.")
        moved = number[4:] + number[:4]
        if int("".join(str(int(c, 36)) for c in moved)) % 97 != 1:
            raise AccountError("This IBAN has a typing mistake. Its check digits do not fit.")
        return f"IBAN:{number}"
    if not re.fullmatch(r"[0-9]{9}", routing):
        raise AccountError("A routing number has 9 digits.")
    if sum(int(d) * w for d, w in zip(routing, (3, 7, 1) * 3, strict=True)) % 10:
        raise AccountError("This routing number has a typing mistake. Its check digit does not fit.")
    if not re.fullmatch(r"[0-9]{4,17}", number):
        raise AccountError("A US account number has 4 to 17 digits.")
    return f"US:{routing}:{number}"


def parts(account: str) -> dict:
    """The two fields a payment file holds for this account."""
    kind, *rest = account.split(":")
    return {"routing": "" if kind == "IBAN" else rest[0], "number": rest[-1]}


def masked(account: str) -> str:
    kind, *rest = account.split(":")
    return f"{'IBAN' if kind == 'IBAN' else 'routing ' + rest[0] + ', account'} ending {rest[-1][-4:]}"
