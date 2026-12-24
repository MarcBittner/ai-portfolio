"""Pairing records of two suppliers, and the two halves of an own transfer."""
import random
from datetime import date
from itertools import permutations

from helpers import job, made

from switchcheck import matching
from switchcheck.attributes import read_side, sort_uses
from switchcheck.compare import compare
from switchcheck.definitions import choose
from switchcheck.matching import pair

V2 = choose({"base": "v2", "edit": None})
SAVINGS = [{"id": "chk", "kind": "deposit", "name": "Checking", "mask": "1", "balance_cents": 0},
           {"id": "sav", "kind": "deposit", "name": "Savings", "mask": "2", "balance_cents": 0}]


def best_by_trying_all(a, b, limit):
    if len(a) > len(b):
        a, b = b, a
    best = (0, 0)
    for chosen in permutations(range(len(b)), len(a)):
        gaps = [abs(x - b[j]) for x, j in zip(a, chosen, strict=True) if abs(x - b[j]) <= limit]
        best = max(best, (len(gaps), -sum(gaps)))
    return best


def score(a, b, pairs):
    assert len({i for i, _ in pairs}) == len({j for _, j in pairs}) == len(pairs)
    return len(pairs), -sum(abs(a[i] - b[j]) for i, j in pairs)


def test_against_trying_every_pairing(monkeypatch):
    rng = random.Random(3)
    for round_ in range(400):
        # Both ways of solving a cluster must reach the best total: the general one and the one for large groups.
        monkeypatch.setattr(matching, "SMALL", 40 if round_ % 2 else 0)
        a, b = ([rng.randint(0, 14) for _ in range(rng.randint(0, 6))] for _ in range(2))
        pairs = pair([(d, "") for d in a], [(d, "") for d in b], 4)
        assert all(abs(a[i] - b[j]) <= 4 for i, j in pairs)
        assert score(a, b, pairs) == best_by_trying_all(a, b, 4)


def test_wording_only_breaks_ties():
    assert sorted(pair([(5, "COFFEE BAR"), (5, "BOOK SHOP")], [(5, "BOOK SHOP 11"), (5, "COFFEE BAR 7")], 4)) == [(0, 1), (1, 0)]
    assert pair([(5, "COFFEE BAR")], [(6, "COFFEE BAR"), (5, "ELSE")], 4) == [(0, 1)]


FILLER = [("2025-11-20", 100, "out", "FIRST"), ("2025-12-20", 90000, "in", "PAY")]


def test_two_equal_purchases_on_one_day_stay_two():
    two = [*FILLER, ("2026-05-04", 450, "out", "COFFEE BAR"), ("2026-05-04", 450, "out", "COFFEE BAR")]
    same = compare(job("A", made(two), made(two)))["result"]
    assert same["changed"] == "same"
    one = compare(job("A", made(two), made(two[:-1]), detail=True))
    assert one["result"]["causes"] == {"other": ["average_spending"]}
    assert [r["right"] for r in one["detail"]["rows"]] == [None]


def test_a_date_that_moves_over_a_month_end_is_one_record_not_two():
    left = [*FILLER, ("2026-03-31", 120000, "in", "GIFT")]
    right = [*FILLER, ("2026-04-02", 120000, "in", "GIFT")]
    reply = compare(job("A", made(left), made(right)))
    assert reply["result"]["moved"] == []
    # On the edge of the window the same two days do move the number, and the row shows both dates.
    left, right = ([*FILLER, (d, 120000, "in", "GIFT")] for d in ("2025-12-14", "2025-12-15"))
    reply = compare(job("A", made(left), made(right), detail=True))
    row = next(r for r in reply["detail"]["rows"] if "average_income" in r["moves"])
    assert (next(iter(row["moves"].values())), row["left"]["date"], row["right"]["date"]) == (["other"], "2025-12-14", "2025-12-15")


def uses(records, accounts=None):
    return [r.use for r in sort_uses(read_side(made(records, accounts or SAVINGS)), V2, True).records]


def test_own_transfers_pair_one_to_one_within_three_days():
    assert uses([("2026-03-01", 5000, "out", "ONLINE 1", "sav"), ("2026-03-04", 5000, "in", "ONLINE 1", "chk")]) == ["transfer"] * 2
    assert uses([("2026-03-01", 5000, "out", "ONLINE 1", "sav"), ("2026-03-05", 5000, "in", "ONLINE 1", "chk")]) == ["spending", "income"]
    assert uses([("2026-03-01", 5000, "out", "ONLINE 1", "sav"), ("2026-03-01", 5000, "in", "A", "chk"),
                 ("2026-03-02", 5000, "in", "B", "chk")]) == ["transfer", "transfer", "income"]
    assert uses([("2026-03-01", 5000, "out", "X", "chk"), ("2026-03-01", 5000, "in", "Y", "chk")]) == ["spending", "income"]


def test_regular_pay_is_never_taken_for_a_transfer():
    fridays = [date.fromordinal(date(2026, 1, 2).toordinal() + 14 * i).isoformat() for i in range(6)]
    records = [(d, 80000, "in", "EMPLOYER PAYROLL", "chk") for d in fridays] + [(d, 80000, "out", "RENT", "sav") for d in fridays]
    assert uses(records) == ["income"] * 6 + ["spending"] * 6


def test_a_missing_half_is_excluded_by_wording_and_marked():
    assert uses([("2026-03-03", 60000, "in", "TRANSFER FROM SAVINGS", "chk")]) == ["transfer_not_proven"]
    assert uses([("2026-03-03", 60000, "in", "ONLINE BANKING 4471", "chk")]) == ["income"]
