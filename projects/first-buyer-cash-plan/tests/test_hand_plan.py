"""Test ranges, $240,000, every timing usual, worked out on paper before the engine. Thousands of dollars.

Three buyers. A and B sign in month 6 and trial in months 6-9, C waits for a free slot: signs 10, trials 10-13.
Setup 50 a month in months 1-3. Team 80 a month. Each running trial 10 a month. Trial fee one month after it ends.
License starts three months after the month following the trial (13, 13, 17), 25 a month, paid a month in arrears,
support 3 a month for each license.
"""

from buyercash import engine

HAND = [  # month, money in, money out, cash at month end
    (1, 0, 130, 1520), (2, 0, 130, 1390), (3, 0, 130, 1260), (4, 0, 80, 1180), (5, 0, 80, 1100),
    (6, 0, 100, 1000), (7, 0, 100, 900), (8, 0, 100, 800), (9, 0, 100, 700),
    (10, 480, 90, 1090), (11, 0, 90, 1000), (12, 0, 90, 910), (13, 0, 96, 814),
    (14, 290, 86, 1018), (15, 50, 86, 982), (16, 50, 86, 946), (17, 50, 89, 907),
    (18, 75, 89, 893), (19, 75, 89, 879), (20, 75, 89, 865), (21, 75, 89, 851), (22, 75, 89, 837),
    (23, 75, 89, 823), (24, 75, 89, 809), (25, 75, 89, 795), (26, 75, 89, 781), (27, 75, 89, 767),
    (28, 75, 89, 753), (29, 75, 89, 739), (30, 75, 89, 725), (31, 75, 89, 711), (32, 75, 89, 697),
    (33, 75, 89, 683), (34, 75, 89, 669), (35, 75, 89, 655), (36, 75, 89, 641),
]


def test_all_36_months():
    run = engine.run(engine.load(), "range", 240000, ("usual", "usual", "usual"))
    got = [(m.month, m.money_in, m.money_out, m.cash) for m in run.months]
    assert got == [(n, i * 1000, o * 1000, c * 1000) for n, i, o, c in HAND]
    assert (run.first_payment, run.sales, run.cash_needed, run.lasts, run.carries) == (10, 2345000, 1009000, True, None)
