"""A stand-in ERP with the failures a real one has."""

from decimal import Decimal

from . import db


class Unavailable(Exception):
    pass


MODES = {
    "ok": "ERP answers normally",
    "flaky": "ERP times out twice, then answers",
    "reply_lost": "ERP saves the document, but the reply is lost",
    "down": "ERP is down",
}


def post(tenant_id: str, key: str, amount: Decimal, mode: str, attempt: int) -> tuple[str, bool]:
    """Returns (document number, already_existed)."""
    if mode == "down" or (mode == "flaky" and attempt <= 2):
        raise Unavailable("timed out")
    with db.tenant(tenant_id) as c:
        row = c.execute(
            "INSERT INTO erp_documents (tenant_id, idempotency_key, amount) VALUES (%s,%s,%s) "
            "ON CONFLICT DO NOTHING RETURNING number", (tenant_id, key, amount)).fetchone()
        existed = row is None
        if existed:
            row = c.execute("SELECT number FROM erp_documents WHERE idempotency_key = %s", (key,)).fetchone()
    if mode == "reply_lost" and attempt == 1:
        raise Unavailable("connection dropped before the reply")
    return f"ERP-{row['number']:05d}", existed
