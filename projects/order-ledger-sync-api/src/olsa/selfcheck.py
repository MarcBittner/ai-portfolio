"""Named invariants, run by the page's "Run checks" button and by pytest."""
from __future__ import annotations

from collections.abc import Callable

from .ledger import MAX_ATTEMPTS, Conflict, Service, split_amount

ORDER = {"order_id": "A-1", "customer": "Acme", "subtotal_cents": 10000}


def _replay_posts_once() -> None:
    s = Service()
    first = s.submit("k1", ORDER)
    again = s.submit("k1", ORDER)
    assert again["replayed"] and not first["replayed"]
    assert len(s.entries()) == 3


def _key_reuse_rejected() -> None:
    s = Service()
    s.submit("k1", ORDER)
    try:
        s.submit("k1", {**ORDER, "subtotal_cents": 99})
    except Conflict:
        return
    raise AssertionError("different payload under the same key was accepted")


def _retry_recovers() -> None:
    s = Service()
    s.erp.fail_next = 2
    r = s.submit("k1", ORDER)
    assert r["status"] == "posted" and r["attempts"] == 3


def _retry_is_bounded() -> None:
    s = Service()
    s.erp.fail_next = 99
    r = s.submit("k1", ORDER)
    assert r["status"] == "failed" and r["attempts"] == MAX_ATTEMPTS and s.entries() == []


def _failed_order_recovers_later() -> None:
    s = Service()
    s.erp.fail_next = 99
    s.submit("k1", ORDER)
    s.erp.fail_next = 0
    assert s.retry_failed() == ["A-1"] and s.trial_balance()["balanced"]


def _tax_rounds_to_cents() -> None:
    assert split_amount(10000) == {"subtotal": 10000, "tax": 825, "total": 10825}
    assert split_amount(1)["tax"] == 0 and split_amount(61)["tax"] == 5


def _ledger_balances() -> None:
    s = Service()
    for i in range(5):
        s.submit(f"k{i}", {"order_id": f"O{i}", "customer": "c", "subtotal_cents": 1234 + i * 77})
    assert s.trial_balance()["balanced"]


def _reconcile_finds_and_repairs_drift() -> None:
    s = Service()
    s.submit("k1", ORDER)
    s.tamper("A-1")
    assert len(s.reconcile()) == 1
    s.reconcile(repair=True)
    assert s.reconcile() == [] and s.trial_balance()["balanced"]


CHECKS: dict[str, Callable[[], None]] = {
    "replaying a key posts once": _replay_posts_once,
    "reusing a key with a new payload is rejected": _key_reuse_rejected,
    "retry recovers from a flaky downstream": _retry_recovers,
    "retry stops at the attempt limit": _retry_is_bounded,
    "a failed order can be posted later": _failed_order_recovers_later,
    "tax is integer cents, rounded half up": _tax_rounds_to_cents,
    "debits equal credits": _ledger_balances,
    "reconcile finds drift and repairs it": _reconcile_finds_and_repairs_drift,
}


def run_all() -> list[dict]:
    out = []
    for name, fn in CHECKS.items():
        try:
            fn()
            out.append({"name": name, "ok": True, "detail": ""})
        except AssertionError as e:
            out.append({"name": name, "ok": False, "detail": str(e) or "assertion failed"})
    return out
