"""The piles: one dot for each county, none on top of another, each over its own census."""
import math
import random

from countypeak.layout import pack, piles


def overlaps(xs, ys, rs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    big = max(rs)
    worst = 0.0
    for a, i in enumerate(order):
        for j in order[a + 1 :]:
            if xs[j] - xs[i] > rs[i] + big:
                break
            worst = max(worst, rs[i] + rs[j] - math.hypot(xs[i] - xs[j], ys[i] - ys[j]))
    return worst


def test_equal_dots_fill_rows_from_the_bottom():
    column = [0] * 30 + [1] * 3
    r, xs, ys = piles(column, order=list(range(33)), columns=[10, 60], width=20, base=100, height=90)
    assert overlaps(xs, ys, [r] * 33) <= 0
    assert max(ys) <= 100 - r and min(ys) >= 10
    assert all(abs(xs[i] - [10, 60][column[i]]) <= 10 - r for i in range(33))


def test_packed_circles_keep_their_area_and_never_overlap():
    rng = random.Random(1)
    column = [rng.randrange(3) for _ in range(400)]
    weight = [int(10 ** rng.uniform(2, 6)) for _ in range(400)]
    k, xs, ys = pack(column, weight, columns=[50, 150, 250], width=90, base=500, height=480)
    rs = [math.sqrt(k * w) for w in weight]
    assert overlaps(xs, ys, rs) <= 1e-6
    assert min(y - r for y, r in zip(ys, rs)) >= 20
    assert all(abs(xs[i] - [50, 150, 250][column[i]]) + rs[i] <= 45 + 1e-6 for i in range(400))
