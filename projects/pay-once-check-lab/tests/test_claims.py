import os
import threading
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from payonce import attacks, claims, db
from payonce.bank import Bank
from payonce.claims import Crash, NotAllowed

if not os.environ.get("DATABASE_URL"):
    pytest.exit("Set DATABASE_URL to a PostgreSQL database these tests may write to", 2)


@pytest.fixture(scope="module")
def pool():
    p = db.open_pool()
    yield p
    p.close()


@pytest.fixture
def check(pool):
    return claims.write_check(pool, "test-owner", os.urandom(8).hex(), "Payer", "Payee", 125_000, "")


def bank(pool, behaviour="answers", seconds=0.0):
    return Bank(pool, behaviour, seconds)


def money(pool, check):
    return sum(t["amount_cents"] for t in Bank(pool).paid(check["id"])), claims.booked(pool, check["id"])


def together(*jobs):
    gate = threading.Barrier(len(jobs))

    def run(job):
        gate.wait(10)
        try:
            return job()
        except NotAllowed as e:
            return str(e)

    with ThreadPoolExecutor(len(jobs)) as t:
        return list(t.map(run, jobs))


def test_twenty_deposits_at_once_pay_once(pool, check):
    out = together(*[lambda k=k: claims.deposit(pool, bank(pool, seconds=0.02), check, k) for k in ("instant", "ach") * 10])
    assert sum(isinstance(x, dict) for x in out) == 1
    assert money(pool, check) == (125_000, 125_000)


def test_the_database_itself_refuses_a_second_live_claim(pool, check):
    claims.claim(pool, check["id"], "instant")
    with pool.connection() as c, pytest.raises(psycopg.errors.UniqueViolation):
        c.execute("INSERT INTO claims (check_id, kind, state, reference) VALUES (%s, 'ach', 'claimed', 'x')", (check["id"],))


def test_a_lost_answer_blocks_every_other_way_until_the_bank_is_asked(pool, check):
    assert claims.deposit(pool, bank(pool, "loses_answer"), check, "instant")["state"] == "unknown"
    for other in (lambda: claims.deposit(pool, bank(pool), check, "ach"), lambda: claims.void(pool, check),
                  lambda: claims.print_copy(pool, check)):
        with pytest.raises(NotAllowed, match="may already be paid"):
            other()
    assert money(pool, check) == (125_000, 0)
    assert claims.recover(pool, bank(pool), check)["state"] == "done"
    assert money(pool, check) == (125_000, 125_000)


def test_a_lost_request_is_sent_again_with_the_same_reference(pool, check):
    first = claims.deposit(pool, bank(pool, "loses_request"), check, "ach")
    assert money(pool, check) == (0, 0)
    again = claims.recover(pool, bank(pool), check)
    assert (again["state"], again["reference"]) == ("done", first["reference"])
    assert money(pool, check) == (125_000, 125_000)


def test_a_refusal_frees_the_check(pool, check):
    assert claims.deposit(pool, bank(pool, "refuses"), check, "instant")["state"] == "refused"
    assert claims.deposit(pool, bank(pool), check, "ach")["state"] == "done"
    assert money(pool, check) == (125_000, 125_000)


def test_the_bank_keeps_its_first_answer_for_a_reference(pool, check):
    held, _ = claims.claim(pool, check["id"], "instant")
    claims.send(pool, bank(pool, "loses_answer"), check, held)
    assert claims.send(pool, bank(pool, "refuses"), check, held)["state"] == "done"


def test_a_crash_after_the_bank_paid_is_finished_by_the_recovery_job(pool, check):
    with pytest.raises(Crash):
        claims.deposit(pool, bank(pool), check, "instant", crash_after_bank=True)
    assert money(pool, check) == (125_000, 0)
    assert claims.recover_all(pool, bank(pool), 0) >= 1
    assert money(pool, check) == (125_000, 125_000)


def test_many_recoveries_at_once_book_once(pool, check):
    claims.deposit(pool, bank(pool, "loses_request"), check, "instant")
    together(*[lambda: claims.recover(pool, bank(pool), check)] * 10)
    assert money(pool, check) == (125_000, 125_000)


def test_void_and_deposit_have_one_winner(pool):
    for i in range(20):
        c = claims.write_check(pool, "test-owner", os.urandom(8).hex(), "P", "Q", 100 + i, "")
        paid, voided = together(lambda c=c: claims.deposit(pool, bank(pool), c, "instant"), lambda c=c: claims.void(pool, c))
        assert isinstance(paid, dict) != isinstance(voided, dict)
        assert money(pool, c) == ((100 + i,) * 2 if isinstance(paid, dict) else (0, 0))


def test_paper_is_cashed_once_for_the_written_amount(pool, check):
    claims.print_copy(pool, check)
    with pytest.raises(NotAllowed, match="Cancel it first"):
        claims.deposit(pool, bank(pool), check, "instant")
    with pytest.raises(NotAllowed, match="amount"):
        claims.present_paper(pool, bank(pool), check, 925_000)
    out = together(*[lambda: claims.present_paper(pool, bank(pool), check, 125_000)] * 6)
    assert sum(isinstance(x, dict) for x in out) == 1
    assert money(pool, check) == (125_000, 125_000)


def test_cancelled_paper_is_refused_and_the_screen_works_again(pool, check):
    claims.print_copy(pool, check)
    claims.cancel_paper(pool, check)
    with pytest.raises(NotAllowed, match="not valid"):
        claims.present_paper(pool, bank(pool), check, 125_000)
    assert claims.deposit(pool, bank(pool), check, "instant")["state"] == "done"


def test_cancel_and_cash_have_one_winner(pool):
    for _ in range(20):
        c = claims.write_check(pool, "test-owner", os.urandom(8).hex(), "P", "Q", 500, "")
        claims.print_copy(pool, c)
        cashed, cancelled = together(lambda c=c: claims.present_paper(pool, bank(pool), c, 500), lambda c=c: claims.cancel_paper(pool, c))
        assert isinstance(cashed, dict) != isinstance(cancelled, dict)
        assert money(pool, c) == ((500, 500) if isinstance(cashed, dict) else (0, 0))


def test_a_returned_transfer_reverses_the_books_and_frees_the_check(pool, check):
    claims.deposit(pool, bank(pool), check, "ach")
    together(*[lambda: claims.bank_returns(pool, bank(pool), check)] * 4)
    assert money(pool, check) == (0, 0)
    claims.deposit(pool, bank(pool), check, "instant")
    assert money(pool, check) == (125_000, 125_000)


def test_each_claim_books_two_sides_that_cancel(pool, check):
    claims.deposit(pool, bank(pool), check, "ach")
    with pool.connection() as c:
        rows = c.execute("SELECT account, amount_cents FROM entries e JOIN claims k ON k.id = e.claim_id WHERE check_id = %s "
                         "ORDER BY account", (check["id"],)).fetchall()
    assert [(r["account"], r["amount_cents"]) for r in rows] == [("payee", 125_000), ("payer", -125_000)]


def test_the_same_order_twice_writes_one_check(pool):
    key = os.urandom(8).hex()
    out = together(*[lambda: claims.write_check(pool, "test-owner", key, "P", "Q", 700, "")["id"]] * 8)
    assert len(set(out)) == 1
    with pytest.raises(NotAllowed, match="different check"):
        claims.write_check(pool, "test-owner", key, "P", "Q", 701, "")


@pytest.mark.parametrize("name", attacks.ATTACKS)
def test_each_attack_hurts_read_then_pay_code_and_not_this_design(pool, name):
    out = attacks.attack(pool, name, 125_000, 12)
    assert out["plain"]["faults"]
    assert out["guarded"]["faults"] == []
    assert out["guarded"]["paid_times"] == 1 and out["guarded"]["booked_cents"] == 125_000


def test_the_index_shown_on_the_page_is_read_from_the_database(pool):
    assert "UNIQUE INDEX one_live_claim_per_check" in attacks.the_index(pool)


def test_read_then_pay_code_with_a_reference_passes_three_attacks(pool, monkeypatch):
    class WithReference(Bank):
        def pay(self, check_id, kind, amount_cents, reference):
            # Paper comes from another bank, which knows no reference of ours.
            super().pay(check_id, kind, amount_cents, None if kind == "paper" else check_id)

    monkeypatch.setattr(attacks, "Bank", WithReference)
    passed = {n for n in attacks.ATTACKS if not attacks.one(attacks.Plain, pool, n, 125_000, 12)["faults"]}
    assert passed == {"presses", "lost", "crash"}
