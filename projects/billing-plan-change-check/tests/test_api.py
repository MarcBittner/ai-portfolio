from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from plancheck import check as checker
from plancheck.main import app

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()


def check(**change):
    return client.post("/api/check", json=SAMPLE | change)


def test_the_guided_path_from_do_not_release_to_may_go():
    first = check().json()
    assert not first["may_go"]
    assert first["counts"] | {} == {
        "policies": 40,
        "breaks": 10,
        "worse": 0,
        "repairs": 4,
        "already": 2,
        "same": 0,
        "cents": 0,
        "changed": 40,
    }
    assert first["take_out"] == ["invoice/@leadDays", "adjustment/@recalculate"]

    lead = next(c for c in first["changes"] if c["path"] == "invoice/@leadDays")
    assert (lead["breaks"], lead["nearest"]) == (5, "22")
    edited = client.post(
        "/api/edit",
        json={
            "current": SAMPLE["current"],
            "proposed": SAMPLE["proposed"],
            "take_out": ["adjustment/@recalculate"],
            "use": {"invoice/@leadDays": "22"},
        },
    )
    xml = edited.json()["proposed"]
    assert "<!-- complaint" in xml and 'leadDays="22"' in xml and 'recalculate="unbilled"' in xml
    second = check(proposed=xml).json()
    assert second["may_go"] and second["counts"]["repairs"] == 4 and len(second["changes"]) == 4
    # One day less is one too few.
    assert not check(proposed=xml.replace('leadDays="22"', 'leadDays="21"')).json()["may_go"]


def test_one_policy_side_by_side():
    got = client.post("/api/account", json=SAMPLE | {"account": "DF-20127"}).json()
    three = got["invoices"][3]
    assert three["now"]["notice"] is None and three["new"]["notice"] == "2026-04-13"
    assert three["new"]["billed"] < three["new"]["asks"]
    assert any("holds the old one" in s["text"] for s in got["new"]["story"])


def test_plan_xml_that_cannot_be_used_is_refused_with_the_place():
    for old, new, words in [
        ("</billingPlan>", "", "cannot be read, line"),
        ("<billingPlan", "<!DOCTYPE x><billingPlan", "DOCTYPE"),
        ('leadDays="15"', 'leadDays="0"', "invoice leadDays"),
        ('leadDays="15"', 'leadDays="x"', "invoice leadDays"),
        ('leadDays="15"', "", "leadDays is missing"),
        ('leadDays="15"', 'leadDays="15" lead="3"', "has no setting lead"),
        ('tolerance="5.00"', 'tolerance="5.001"', "nonPay tolerance"),
        ('tolerance="5.00"', 'tolerance="NaN"', "nonPay tolerance"),
        ('increase="spread"', 'increase="Spread"', "nextInvoice or spread"),
        ("<nonPay", "<nonpay/><nonPay", "nonpay"),
        ('noticeDays="10"/>', 'noticeDays="10"><late days="3"/></nonPay>', "<nonPay> cannot hold other elements"),
    ]:
        assert old in SAMPLE["proposed"]
        r = check(proposed=SAMPLE["proposed"].replace(old, new))
        assert r.status_code == 422 and words in r.json()["error"], (new, r.text)


@pytest.mark.parametrize(
    ("book", "words"),
    [
        ("", "first line must be"),
        ("a,b\n1,2", "first line must be"),
        ("account,effective,premium,pays,endorsements", "0 policies"),
        ("account,effective,premium,pays,endorsements\nA,2026-13-01,1200.00,due date,", "row 2, effective"),
        ("account,effective,premium,pays,endorsements\nA,2026-01-01,abc,due date,", "row 2, premium"),
        ("account,effective,premium,pays,endorsements\nA,2026-01-01,Infinity,due date,", "row 2, premium"),
        ("account,effective,premium,pays,endorsements\nA,2026-01-01,1200.00,sometimes,", "row 2, pays"),
        (
            "account,effective,premium,pays,endorsements\nA,2026-01-01,1200.00,due date,2027-02-01 10.00",
            "outside the policy term",
        ),
        (
            "account,effective,premium,pays,endorsements\nA,2026-01-01,1200.00,due date,2026-02-01 -1300.00",
            "no more than the premium",
        ),
        (
            "account,effective,premium,pays,endorsements\nA,2026-01-01,1200.00,due date,\nA,2026-01-01,1200.00,due date,",
            "there twice",
        ),
    ],
)
def test_a_wrong_list_of_policies_is_refused_with_the_row(book, words):
    r = check(book=book)
    assert r.status_code == 422 and words in r.json()["error"], r.text


def test_wrong_rules_and_long_input_get_an_answer_in_words():
    assert check(rules={"pay_days": 0}).json()["error"] == "Days to pay: enter a whole number from 1 to 60."
    assert check(rules={"jump": 0}).json()["error"] == "Largest jump: enter a number from 1.1 to 20."
    assert check(book="x" * 250_000).status_code == 413
    assert client.post("/api/check", content="nonsense").status_code == 422


def test_answers_are_not_cached_and_health_is_there():
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert client.get("/health").json() == {"status": "ok"}


def test_the_largest_book_with_the_most_changes_is_answered():
    head, *rows = SAMPLE["book"].strip().split("\n")
    book = "\n".join([head] + [r.replace("DF-", f"{n}-") for n in range(5) for r in rows])
    r = check(book=book, proposed=SAMPLE["proposed"].replace('installmentFee="4.00"', 'installmentFee="3.00"'))
    assert r.status_code == 200 and r.json()["combinations"] == 64 and r.json()["counts"]["policies"] == 200


def test_checks_that_arrive_together_run_one_after_another(monkeypatch):
    # Two of the largest checks side by side once ran the server out of its 128 MB.
    running, most, review = [], [], checker.review

    def watched(*args):
        running.append(1)
        most.append(len(running))
        try:
            return review(*args)
        finally:
            running.pop()

    monkeypatch.setattr(checker, "review", watched)
    with ThreadPoolExecutor(4) as pool:
        assert {r.status_code for r in pool.map(lambda _: check(), range(4))} == {200}
    assert max(most) == 1
