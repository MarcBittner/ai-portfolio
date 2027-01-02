"""Test ranges, $240,000, every timing usual, worked out on paper before the engine. Thousands of dollars.

Three buyers. A and B sign in month 6 and trial in months 6-9, C waits for a free slot: signs 10, trials 10-13.
Setup 50 a month in months 1-3. Team 80 a month. Each running trial 10 a month. Trial fee one month after it ends.
License starts three months after the month following the trial (13, 13, 17), 25 a month, paid a month in arrears,
support 3 a month for each license.
"""

from buyercash import engine

HAND = [  # month, money in, money out, cash at month end
    (1, 0, 130, 1020), (2, 0, 130, 890), (3, 0, 130, 760), (4, 0, 80, 680), (5, 0, 80, 600),
    (6, 0, 100, 500), (7, 0, 100, 400), (8, 0, 100, 300), (9, 0, 100, 200),
    (10, 480, 90, 590), (11, 0, 90, 500), (12, 0, 90, 410), (13, 0, 96, 314),
    (14, 290, 86, 518), (15, 50, 86, 482), (16, 50, 86, 446), (17, 50, 89, 407),
    (18, 75, 89, 393), (19, 75, 89, 379), (20, 75, 89, 365), (21, 75, 89, 351), (22, 75, 89, 337),
    (23, 75, 89, 323), (24, 75, 89, 309), (25, 75, 89, 295), (26, 75, 89, 281), (27, 75, 89, 267),
    (28, 75, 89, 253), (29, 75, 89, 239), (30, 75, 89, 225), (31, 75, 89, 211), (32, 75, 89, 197),
    (33, 75, 89, 183), (34, 75, 89, 169), (35, 75, 89, 155), (36, 75, 89, 141),
]


def test_all_36_months():
    run = engine.run(engine.load(), "range", 240000, ("usual", "usual", "usual"))
    got = [(m.month, m.money_in, m.money_out, m.cash) for m in run.months]
    assert got == [(n, i * 1000, o * 1000, c * 1000) for n, i, o, c in HAND]
    assert (run.first_payment, run.sales, run.cash_needed, run.lasts, run.carries) == (10, 2345000, 1009000, True, None)
