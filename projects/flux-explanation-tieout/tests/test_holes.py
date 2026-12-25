"""Drafts that sound right, tie to the total, and must still be refused. And books that once got stuck."""
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from fluxtie import agent, main, sample
from fluxtie.board import account_state
from fluxtie.checks import check
from fluxtie.ledger import COLUMNS, Books, Line, parse
from fluxtie.main import app

BOOKS = Books(sample.LINES)
LIMITS = (sample.ALLOWED, sample.THRESHOLD)
client = TestClient(app, raise_server_exceptions=False)


def cited(account, party):
    return [x for x in BOOKS.lines if x.account == account and x.counterparty == party]


def failed(account, *drivers):
    return {c["id"] for c in check(BOOKS, account, {"drivers": list(drivers)}, *LIMITS)["checks"] if not c["ok"]}


def driver(kind, rows, amount, text, words=None):
    line = next((x.id for x in rows if x.memo == words), None)
    return {"kind": kind, "lines": [x.id for x in rows], "amount": amount, "text": text,
            "quote": {"line": line, "words": words} if words else None}


@pytest.mark.parametrize(("account", "party", "kind", "amount", "words"), [
    (sample.RENT, "Kestrel Property", "higher", "30000", "Rent Nov, scanned copy"),
    (sample.INSURANCE, "Anchor Mutual", "higher", "14000", "Premium November, bill not in yet"),
    (sample.TRAVEL, "Expo Halls", "new", "9400", "Trade show booth, second half"),
    (sample.MARKETING, "Expo Halls", "stopped", "-9400", None),
])
def test_an_error_in_the_books_cannot_be_explained_as_a_normal_change(account, party, kind, amount, words):
    text = party + (f" reads \"{words}\"." if words else " has nothing this month.")
    assert failed(account, driver(kind, cited(account, party), amount, text, words)) == {"kind"}


def test_half_of_a_counterparty_is_not_its_change():
    before, now = cited(sample.PAY, "Engineering")
    assert "kind" in failed(sample.PAY, driver("higher", [now], "236500", "Engineering is up $236,500."),
                            driver("higher", [before], "-212000", "Engineering last month."))


@pytest.mark.parametrize(("text", "check_id"), [
    ("Engineering is up on a new product launch.", "reason"), ("Engineering is up, given ten hires.", "reason"),
    ("Engineering is up 40%.", "words"), ("Engineering is up 99,000.", "words"), ("Engineering is up USD 99,000.", "words"),
    ("Engineering fell and rose by $24,500.", "words"), ("Engineering is up $24,500", None),
    ("Engineering is up 11.6%, from $212,000 to $236,500 in November 2026.", None),
    ("6600 Salaries: Engineering increased by 24,500 (PR-11, L128 against L125).", None),
])
def test_words_and_numbers_the_lines_do_not_hold(text, check_id):
    rows = cited(sample.PAY, "Engineering")
    assert [x.id for x in rows] == ["L123", "L126"]
    text = text.replace("L128", "L126").replace("L125", "L123")
    assert failed(sample.PAY, driver("higher", rows, "24500", text)) == ({check_id} if check_id else set())


def bill(i, month, amount, ref="", memo="Rent", party="Lessor", account="Rent", source="BILL"):
    return Line(str(i), f"2026-{month}-10", account, party, source, ref, memo, amount * 100)


def test_a_bill_posted_three_times_is_corrected_twice():
    rows = [bill(1, "10", 9000, "A"), *(bill(i, "11", 9000, "B") for i in (2, 3, 4))]
    ids = []
    for _ in range(2):
        books = Books(rows)
        entry = account_state(books, "Rent", agent.rule_draft(books, "Rent", LIMITS[0]), {}, None, *LIMITS)["entry"]
        ids += [x.id for x in entry["lines"]]
        rows += entry["lines"]
    assert len(set(ids)) == 2 and Books(rows).change(rows) == 0


def test_a_move_between_accounts_with_the_same_first_word_gets_two_ids():
    rows = [bill(1, "10", 9000, account="Office rent"), bill(2, "11", 9000, account="Office supplies"),
            bill(3, "10", 1, account="Office supplies", party="X"), bill(4, "11", 1, account="Office rent", party="X")]
    books = Books(rows)
    entry = account_state(books, "Office rent", agent.rule_draft(books, "Office rent", 0), {}, None, 0, 500000)["entry"]
    assert len({x.id for x in entry["lines"]}) == 2


def test_an_accrual_without_a_number_proves_nothing():
    rows = [bill(1, "10", 9000, source="ACCRUAL"), bill(2, "11", 9000)]
    assert Books(rows).unreversed(rows) == []


def test_the_rules_pass_on_a_large_account_with_long_memos():
    rows = [bill(f"{m}{i}", m, 6000 + (500 + i if m == "11" else 0), f"{m}{i}", f"Order  {m}{i} " + "word " * 80, f"Party {i}")
            for m in ("10", "11") for i in range(300)]
    rows += [bill(f"s{i}", "11", 10, party="Party 1", memo="") for i in range(700)]
    books = Books(rows)
    r = check(books, "Rent", agent.rule_draft(books, "Rent", LIMITS[0]), *LIMITS)
    assert r["ok"], [c for c in r["checks"] if not c["ok"]]


@pytest.mark.parametrize("day", ["20261130", "2026-W48-1"])
def test_other_date_forms_are_refused(day):
    with pytest.raises(ValueError, match="Line 3: date"):
        parse(",".join(COLUMNS) + f"\n1,2026-10-01,A,B,BILL,,,5\n2,{day},A,B,BILL,,,6\n")


def test_a_field_that_is_too_long_is_named():
    with pytest.raises(ValueError, match="Line 2: account is longer than"):
        parse(",".join(COLUMNS) + f"\n1,2026-10-01,{'A' * 200},B,BILL,,,5\n")


@pytest.mark.parametrize("reply", [[], "text", {"choices": [{"message": "x"}]}, {"choices": [{"message": {"content": [1]}}]}])
def test_a_gateway_that_answers_nonsense(monkeypatch, reply):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gate")
    monkeypatch.setattr(agent.httpx, "post", lambda url, **_: httpx.Response(200, json=reply, request=httpx.Request("POST", url)))
    r = client.post("/api/draft", json={"account": sample.FEES})
    assert r.status_code == 200 and "Fixed rules" in r.json()["by"]


def test_a_gateway_address_that_is_no_address(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://[bad")
    assert client.post("/api/draft", json={"account": sample.FEES}).status_code == 200


def test_the_drill_leaves_out_the_largest_driver_whatever_the_order():
    draft = agent.rule_draft(BOOKS, sample.FEES, sample.ALLOWED)
    draft["drivers"].reverse()
    r = client.post("/api/drill", json={"account": sample.FEES, "draft": draft}).json()
    assert all(x["caught"] for x in r)
    assert len(r) >= 9


def test_the_page_learns_how_many_lines_an_account_has():
    r = client.post("/api/board", json={"account": sample.FEES}).json()
    assert r["line_count"] == len(r["lines"]) == 8


def test_large_requests_wait_for_each_other(monkeypatch):
    inside, most = [], []

    def slow(*_):
        inside.append(1)
        most.append(len(inside))
        time.sleep(0.05)
        inside.pop()
        raise ValueError("done")
    monkeypatch.setattr(main, "read", slow)
    with TestClient(app) as shared, ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: shared.post("/api/board", json={"csv": "x" * 300_000}).status_code, range(4)))
    assert got == [422] * 4 and max(most) == 1


def test_a_request_without_a_length_is_refused():
    assert client.post("/api/board", content=iter([b"{}"])).status_code == 411
