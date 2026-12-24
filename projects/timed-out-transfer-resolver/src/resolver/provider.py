"""A stand-in for a mobile money provider.

It commits on its own connection, so money it has moved stays moved even if our side fails.
It does not reject a repeated reference: if we send twice, the household is paid twice.
"""

from . import db

_down = False


class Timeout(Exception):
    pass


class Declined(Exception):
    pass


def set_down(down: bool) -> None:
    """Lets the tests take the status and statement service offline."""
    global _down
    _down = down


def _record(c, reference: str, phone: str, amount: int, status: str) -> None:
    c.execute("INSERT INTO provider.payments (reference, phone, amount, status) VALUES (%s, %s, %s, %s)",
              (reference, phone, amount, status))


def send(reference: str, phone: str, amount: int) -> None:
    with db.connect() as c:
        account = c.execute("SELECT behaviour FROM provider.accounts WHERE phone = %s FOR UPDATE", (phone,)).fetchone()
        behaviour = account["behaviour"] if account else "not_registered"
        if account:
            c.execute("UPDATE provider.accounts SET behaviour = 'answers' WHERE phone = %s", (phone,))
        if behaviour == "not_registered":
            _record(c, reference, phone, amount, "failed")
        elif behaviour == "slow":
            _record(c, reference, phone, amount, "processing")
        elif behaviour != "never_received":
            _record(c, reference, phone, amount, "completed")
    if behaviour == "not_registered":
        raise Declined("number is not registered for mobile money")
    if behaviour != "answers":
        raise Timeout


def status(reference: str) -> str:
    """'completed', 'processing', 'failed' or 'not_found'."""
    if _down:
        raise Timeout
    with db.connect() as c:
        found = {r["status"] for r in c.execute("SELECT status FROM provider.payments WHERE reference = %s",
                                                (reference,))}
        # A slow payment finishes after the first time somebody asks about it.
        c.execute("UPDATE provider.payments SET status = 'completed' WHERE reference = %s AND status = 'processing'",
                  (reference,))
    for answer in ("processing", "completed", "failed"):
        if answer in found:
            return answer
    return "not_found"


def statement() -> list[dict]:
    """Every payment that left the account."""
    if _down:
        raise Timeout
    with db.connect() as c:
        return c.execute("SELECT reference, phone, amount FROM provider.payments WHERE status = 'completed' "
                         "ORDER BY id").fetchall()
