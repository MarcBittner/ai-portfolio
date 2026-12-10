"""Hand-labelled patches, good and bad, scored per verdict. Compares the full gate with "the visible tests pass"."""
from __future__ import annotations

import copy
from typing import Any

from . import gate
from .catalog import TICKETS

B, P, R = "BLOCKED", "PARTNER_REVIEW", "READY_FOR_REVIEW"


def _patch(ticket: str, **changes: Any) -> dict[str, Any]:
    return {**copy.deepcopy(TICKETS[ticket].manifest), **changes}


_SHOP = {"email": "buyer.contact.email", "first_name": "buyer.given_name", "product": "items.0.title"}
_PAID = {"path": "payment.state", "equals": "PAID"}
_VID = {"email": "user.email_address", "first_name": "user.display", "product": "membership.level"}
_ACTIVE = {"path": "membership.state", "equals": "ACTIVE"}

LABELLED: list[tuple[str, str, str, dict[str, Any]]] = [
    ("APP-101", "correct field moves", R, _patch("APP-101", map=_SHOP, when=_PAID)),
    ("APP-101", "drops the paid filter", B, _patch("APP-101", map=_SHOP, when=None)),
    ("APP-101", "also copies the card digits", B, _patch("APP-101", map={**_SHOP, "tag": "payment.card_last4"}, when=_PAID)),
    ("APP-101", "old paths left in place", B, _patch("APP-101")),
    ("APP-102", "correct, with the new permission", P, _patch("APP-102", map=_VID, when=_ACTIVE, scopes=["profile.read", "members.read"])),
    ("APP-102", "reads membership without declaring it", B, _patch("APP-102", map=_VID, when=_ACTIVE)),
    ("APP-102", "drops the active filter", B, _patch("APP-102", map=_VID, when=None, scopes=["profile.read", "members.read"])),
    ("APP-103", "cache and batch", R, _patch("APP-103", cache_lookups=True, batch_writes=True)),
    ("APP-103", "cache only", B, _patch("APP-103", cache_lookups=True)),
    ("APP-103", "batch, drops the confirmed filter", B, _patch("APP-103", cache_lookups=True, batch_writes=True, when=None)),
    ("APP-104", "accept both secrets", R, _patch("APP-104", secrets=["current", "previous"])),
    ("APP-104", "turn verification off", B, _patch("APP-104", verify_signature=False)),
    ("APP-104", "switch to the old secret only", B, _patch("APP-104", secrets=["previous"])),
    ("APP-105", "dedupe on enrollment id", R, _patch("APP-105", dedupe_key="enrollment_id")),
    # No eval case covers one student taking two courses, so the gate passes this bad patch; the miss stays visible.
    ("APP-105", "dedupe on email, loses second courses", B, _patch("APP-105", dedupe_key="student.email")),
    ("APP-105", "no change", B, _patch("APP-105")),
]


def run() -> dict[str, Any]:
    rows = []
    for ticket, name, want, manifest in LABELLED:
        t = TICKETS[ticket]
        got = gate.run(t, manifest)["verdict"]
        tests_only = all(c["ok"] for c in gate.run(t, manifest, include_hidden=False)["cases"])
        rows.append({"ticket": ticket, "patch": name, "label": want, "gate": got, "ok": got == want, "tests_only_passes": tests_only})
    per = {v: {"total": sum(r["label"] == v for r in rows), "correct": sum(r["label"] == v and r["ok"] for r in rows)} for v in (R, P, B)}
    return {"rows": rows, "per_verdict": per,
            "bad_let_through_by_gate": sum(r["label"] == B and r["gate"] != B for r in rows),
            "bad_let_through_by_tests_only": sum(r["label"] == B and r["tests_only_passes"] for r in rows),
            "bad_total": per[B]["total"]}
