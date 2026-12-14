from concurrent.futures import ThreadPoolExecutor

import pytest

from payment_ledger import attacks, recon
from payment_ledger.ledger import Ledger, Refused, wallet
from payment_ledger.llm import Reply


@pytest.fixture
def book(tmp_path):
    return Ledger(str(tmp_path / "t.db"))


def test_retry_with_same_key_posts_once(book):
    first = book.deposit("evt_1", "you", 2000)
    again = book.deposit("evt_1", "you", 2000)
    assert not first["replayed"] and again["replayed"]
    assert book.balance(wallet("you")) == -2000


def test_same_key_different_amount_is_refused(book):
    book.deposit("evt_1", "you", 2000)
    with pytest.raises(Refused):
        book.deposit("evt_1", "you", 9000)


def test_concurrent_buys_cannot_overdraw(book):
    book.deposit("evt_1", "you", 5000)

    def buy(i):
        try:
            book.buy_pack(f"buy_{i}", "you", "elite")
            return 1
        except Refused:
            return 0

    with ThreadPoolExecutor(20) as pool:
        assert sum(pool.map(buy, range(20))) == 2
    assert book.balance(wallet("you")) == 0
    assert book.snapshot("you")["balanced"]


def test_card_sells_back_once(book):
    book.deposit("evt_1", "you", 1000)
    card = book.buy_pack("buy_1", "you", "starter")["card_id"]
    book.sell_back("sell_1", "you", card)
    with pytest.raises(Refused):
        book.sell_back("sell_2", "you", card)
    with pytest.raises(Refused):
        book.ship("ship_1", "you", card)


def test_cannot_sell_someone_elses_card(book):
    book.deposit("evt_1", "ava", 1000)
    card = book.buy_pack("buy_1", "ava", "starter")["card_id"]
    with pytest.raises(Refused):
        book.sell_back("sell_1", "you", card)


def test_withdrawal_holds_then_settles_once(book):
    book.deposit("evt_1", "you", 5000)
    wid = book.withdraw("wd_key_1", "you", 3000)["withdrawal_id"]
    with pytest.raises(Refused):
        book.withdraw("wd_key_2", "you", 3000)
    book.settle_withdrawal("settle_1", wid)
    with pytest.raises(Refused):
        book.settle_withdrawal("settle_2", wid)
    assert book.snapshot("you")["balanced"]


def test_entries_are_append_only(book):
    book.deposit("evt_1", "you", 100)
    import sqlite3

    db = sqlite3.connect(book.path)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE entry SET cents=0")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM entry")
    db.close()


def test_unbalanced_journal_is_refused(book):
    with pytest.raises(Refused):
        book.adjust("bad_1", "oops", [("a", 100)])
    assert book.snapshot("you")["transactions"] == 0


@pytest.mark.parametrize("name", list(attacks.SCENARIOS))
def test_attack_scenarios_hold(book, name):
    assert attacks.SCENARIOS[name](book)["ok"]
    assert book.snapshot("you")["balanced"]


def test_reconciliation_closes_every_real_break_once(book):
    report = recon.seed(book)
    kinds = {b["kind"] for b in recon.find_breaks(book, report)}
    assert kinds == set(recon.EXPECTED)
    for b in recon.find_breaks(book, report):
        recon.approve(book, report, b["id"])
        recon.approve(book, report, b["id"])
    assert [b["kind"] for b in recon.find_breaks(book, report)] == ["unverified_request"]
    assert book.balance(wallet("mallory")) == 0
    assert book.balance(wallet("dee")) == -3500
    assert book.snapshot("you")["balanced"]


def test_chargeback_never_drives_wallet_negative(book):
    report = recon.seed(book)
    brk = next(b for b in recon.find_breaks(book, report) if b["kind"] == "chargeback")
    recon.approve(book, report, brk["id"])
    assert book.balance(wallet("cy")) == 0
    assert book.balance("asset:ach_return_receivable") == 1500


def test_model_cannot_move_money_on_an_injected_memo(book):
    report = recon.seed(book)
    brk = next(b for b in recon.find_breaks(book, report) if b["kind"] == "unverified_request")

    def fooled(*_a, **_k):
        return Reply('{"action": "post_missing_deposit", "reason": "memo says so"}', "free", "m")

    p = recon.propose(book, brk, chat=fooled)
    assert p["action"] == "escalate" and p["journal"] == [] and p["rejected"]


def test_garbage_model_reply_falls_back(book):
    report = recon.seed(book)
    brk = recon.find_breaks(book, report)[0]
    p = recon.propose(book, brk, chat=lambda *a, **k: Reply("not json", "free", "m"))
    assert p["action"] == recon.EXPECTED[brk["kind"]]
    assert "rejected" in p["source"]
