import json
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Connection, text

from .db import TODAY, audit, revision


class PayerAuth(BaseModel):
    """The one internal shape both payer layouts are translated into."""

    auth_number: str
    member_id: str
    cpt: str
    status: Literal["approved", "pended", "denied"]
    units_approved: int = Field(ge=0)
    units_used: int = Field(ge=0)
    valid_from: date
    valid_to: date


class NewLayout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorizationNumber: str
    subscriberId: str
    serviceCode: str
    decision: str
    unitsApproved: int
    unitsUsed: int
    effectiveDate: date
    terminationDate: date


DECISIONS = {"APPROVED": "approved", "PENDED": "pended", "DENIED": "denied"}


def new_layout_file() -> list[dict]:
    """The payer's file after its format change: renewals, two decisions, and two rows nobody can trust."""

    def row(n: int, member: int, cpt: str, decision: str, approved: int, used: int) -> dict:
        return {
            "authorizationNumber": f"AUTH-{n}",
            "subscriberId": f"M{member}",
            "serviceCode": cpt,
            "decision": decision,
            "unitsApproved": approved,
            "unitsUsed": used,
            "effectiveDate": str(TODAY),
            "terminationDate": str(TODAY + timedelta(days=90)),
        }

    return [
        row(5003, 1003, "95810", "APPROVED", 4, 2),
        row(5004, 1004, "97110", "APPROVED", 12, 2),
        row(5005, 1005, "70553", "APPROVED", 3, 0),
        row(5040, 1007, "95810", "APPROVED", 2, 0),
        row(5008, 1008, "97110", "VOIDED", 6, 0),
        row(5041, 9999, "97110", "APPROVED", 6, 0),
    ]


def adapt(raw: dict) -> PayerAuth:
    src = NewLayout.model_validate(raw)
    if src.decision not in DECISIONS:
        raise ValueError(f"unknown decision code '{src.decision}'")
    return PayerAuth(
        auth_number=src.authorizationNumber,
        member_id=src.subscriberId,
        cpt=src.serviceCode,
        status=DECISIONS[src.decision],
        units_approved=src.unitsApproved,
        units_used=src.unitsUsed,
        valid_from=src.effectiveDate,
        valid_to=src.terminationDate,
    )


def store(conn: Connection, a: PayerAuth) -> str:
    rev = revision(conn)
    cols = {k: v for k, v in a.model_dump().items() if k not in ("units_approved", "units_used")}
    # During the expand phase every write goes to both the old and the new columns.
    if rev in ("0001", "0002"):
        cols["units_remaining"] = a.units_approved - a.units_used
    if rev in ("0002", "0003"):
        cols["units_approved"], cols["units_used"] = a.units_approved, a.units_used
    old = conn.execute(
        text("SELECT * FROM authorizations WHERE auth_number = :a"), {"a": a.auth_number}
    ).mappings().first()
    if old and all(old[k] == v for k, v in cols.items()):
        return "unchanged"
    names = ", ".join(cols)
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c != "auth_number")
    conn.execute(
        text(
            f"INSERT INTO authorizations ({names}) VALUES ({', '.join(':' + c for c in cols)}) "
            f"ON CONFLICT (auth_number) DO UPDATE SET {updates}"
        ),
        cols,
    )
    return "updated" if old else "added"


def load(conn: Connection, adapter_on: bool) -> dict:
    counts = {"added": 0, "updated": 0, "unchanged": 0, "quarantined": 0}
    for raw in new_layout_file():
        key = raw["authorizationNumber"]
        reason = None
        if not adapter_on:
            reason = "layout not recognised: the old reader expects AUTH_NO, MEMBER, UNITS_LEFT"
        else:
            try:
                auth = adapt(raw)
                if not conn.execute(
                    text("SELECT 1 FROM members WHERE member_id = :m"), {"m": auth.member_id}
                ).first():
                    raise ValueError(f"member {auth.member_id} is not on the roster")
                counts[store(conn, auth)] += 1
                conn.execute(text("DELETE FROM feed_quarantine WHERE auth_number = :a"), {"a": key})
            except ValidationError as e:
                reason = e.errors()[0]["msg"]
            except ValueError as e:
                reason = str(e)
        if reason:
            counts["quarantined"] += 1
            conn.execute(
                text(
                    "INSERT INTO feed_quarantine VALUES (:a, :p, :r) "
                    "ON CONFLICT (auth_number) DO UPDATE SET payload = excluded.payload, reason = excluded.reason"
                ),
                {"a": key, "p": json.dumps(raw), "r": reason},
            )
    audit(conn, "payer file", f"{'new' if adapter_on else 'old'} reader: " + json.dumps(counts))
    return counts
