"""The payment file and the accounts of one invented night, and the reader's own payments."""
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .copybook import pack, unpack

AMOUNT_BYTES = 5
RECORD = 40
MAX_PAYMENTS = 200
MAX_BALANCE = 990_000_000
DATE = "20270304"

ACCOUNTS = [
    (100101, "ALDER, MIRA", 1254000), (100102, "BRANDT, TOBIAS", 842550), (100107, "CASTRO, INES", 2310075), (100110, "DEMIR, YUSUF", 96020),
    (100118, "EKLUND, SARA", 1530000), (100121, "FERRO, LUCA", 478815), (100125, "GALLO, NINA", 655000), (100130, "HADDAD, OMAR", 1999900),
    (100134, "IVERS, JONAS", 312040), (100139, "JANSEN, PIA", 1175025), (100142, "KOVAC, DARIO", 88000), (100148, "LINDEN, EVA", 2750000),
]

SAMPLE = """\
100101, 210.00, WEB
100107, 385.50, BRANCH 02
100118, 255.00, WEB
100102, 140.25, MAIL
100130, 333.00, WEB
100121, 98.40, WEB
100110, 120.00, BRANCH 02
100134, -52.00, REVERSAL
100139, 195.85, WEB
100125, 131.00, MAIL
100148, 458.00, WEB
100148, 42.00, WEB EXTRA
100142, X'2020202020', BRANCH 04
100101, 25.00, WEB EXTRA
100107, 60.00, WEB
100118, 255.00, MAIL
100102, 17.75, WEB
100130, 90.00, BRANCH 02
100999, 75.00, MAIL
100121, 98.40, WEB
100110, 40.10, WEB
100139, 12.00, WEB
100125, 131.00, WEB
100134, 88.00, BRANCH 02
TRAILER, 24, 3289.25"""


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Payment:
    no: int
    account: str
    amount: bytes
    reference: str

    @property
    def cents(self) -> int | None:
        value, fault = unpack(self.amount, 0)
        return None if fault else int(value)

    def record(self) -> bytes:
        return b"D" + self.account.encode() + DATE.encode() + self.amount + self.reference.encode().ljust(12) + b" " * 8


@dataclass(frozen=True)
class Night:
    payments: tuple[Payment, ...]
    count: int
    total: int
    stated: bool = True  # False: the reader gave no trailer, so the desk added one that fits

    def file(self) -> bytes:
        head = b"H" + b"0" * 6 + DATE.encode() + pack(0, AMOUNT_BYTES) + b" " * 20
        tail = b"T" + f"{self.count:06}".encode() + pack(self.total, 6) + b" " * 27
        return head + b"".join(p.record() for p in self.payments) + tail


def money(text: str) -> int:
    if not re.fullmatch(r"-?\d{1,9}(\.\d{1,2})?", text):
        raise InvalidOperation
    return int(Decimal(text) * 100)


def read(text: str) -> Night:
    payments: list[Payment] = []
    trailer = None
    faults: list[str] = []
    for no, raw in enumerate(text.replace("\r", "").split("\n"), 1):
        if not raw.strip():
            continue
        cells = [c.strip() for c in raw.split(",")]
        if trailer:
            faults.append(f"Line {no} stands after the trailer")
            break
        if cells[0].upper() == "TRAILER":
            try:
                trailer = (int(cells[1]), money(cells[2]))
                if not 0 <= trailer[0] <= 999999:
                    raise ValueError
            except (IndexError, ValueError, InvalidOperation):
                faults.append(f"Line {no}: write the trailer as TRAILER, count, total")
            continue
        if len(cells) not in (2, 3):
            faults.append(f"Line {no}: write account, amount, reference")
            continue
        if not re.fullmatch(r"[0-9]{6}", cells[0]):
            faults.append(f"Line {no}: the account must have 6 digits")
            continue
        try:
            if m := re.fullmatch(r"[Xx]'([0-9A-Fa-f]{10})'", cells[1]):
                amount = bytes.fromhex(m[1])
            else:
                amount = pack(money(cells[1]), AMOUNT_BYTES)
        except (ValueError, InvalidOperation):
            faults.append(f"Line {no}: the amount must be a number up to 9999999.99, or 5 bytes such as X'2020202020'")
            continue
        reference = cells[2] if len(cells) == 3 else ""
        if len(reference) > 12 or not re.fullmatch(r"[ -~]*", reference):
            faults.append(f"Line {no}: the reference may have 12 plain characters")
            continue
        payments.append(Payment(len(payments) + 1, cells[0], amount, reference))
        if len(payments) > MAX_PAYMENTS:
            raise InputError(f"The desk takes at most {MAX_PAYMENTS} payments.")
    if faults:
        raise InputError(". ".join(faults[:6]) + ".")
    if not payments:
        raise InputError("There is no payment in the file.")
    count, total = trailer or (len(payments), sum(p.cents or 0 for p in payments))
    opening = {f"{no:06}": cents for no, _, cents in ACCOUNTS}
    for account in {p.account for p in payments}:
        # Twice, because an unsafe restart posts a payment twice. PAYPOST has no ON SIZE ERROR and would drop the top digit.
        if opening.get(account, 0) + 2 * sum(abs(p.cents or 0) for p in payments if p.account == account) > MAX_BALANCE:
            raise InputError(f"The payments for account {account} are too large for a balance of PIC S9(7)V99. Use smaller amounts.")
    return Night(tuple(payments), count, total, trailer is not None)


def accounts_file() -> bytes:
    return b"".join(f"{no:06}".encode() + name.encode().ljust(20) + pack(cents, 5) + b"20270204" + b" " for no, name, cents in ACCOUNTS)


def balances(unloaded: bytes) -> dict[str, int]:
    out = {}
    for at in range(0, len(unloaded), RECORD):
        row = unloaded[at:at + RECORD]
        out[row[:6].decode()] = int(unpack(row[26:31], 0)[0])
    return out
