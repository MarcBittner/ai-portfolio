import random

from royalty_ledger import service
from royalty_ledger.models import AllocRun, LegacyUsage


def test_largest_remainder_always_adds_up():
    rng = random.Random(7)
    for _ in range(300):
        weights = [rng.randint(0, 900) for _ in range(rng.randint(1, 12))]
        total = rng.randint(0, 10**7)
        parts = service.largest_remainder(total, weights)
        assert sum(parts) == (total if sum(weights) else 0)
        assert all(p >= 0 for p in parts)


def test_naive_rounding_drifts_where_largest_remainder_does_not():
    weights, total = [1, 1, 1], 100
    assert sum(round(total * w / 3) for w in weights) == 99
    assert sum(service.largest_remainder(total, weights)) == 100


def test_every_period_adds_up_to_its_pool(allocated):
    runs = service.latest_runs()
    assert len(runs) == 3
    for r in runs:
        assert r.paid_cents + r.held_cents + r.escrow_cents == r.pool_cents
        assert sum(line.amount_cents for line in r.lines.all()) == r.pool_cents


def test_unmatched_recording_goes_to_escrow(allocated):
    assert any(r.escrow_cents > 0 for r in service.latest_runs())


def test_small_owner_is_held_not_paid():
    out = service.compute([("webcast", "A", 1), ("webcast", "B", 999_999)], {"A": [("X", 100)], "B": [("Y", 100)]},
                          {"webcast": 100_000})
    status, paid, held, _ = service._classify(out["totals"])
    assert status["X"] == "held" and status["Y"] == "paid" and paid + held == 100_000


def test_split_ownership_is_divided_by_share():
    out = service.compute([("webcast", "A", 10)], {"A": [("X", 60), ("Y", 40)]}, {"webcast": 1001})
    assert out["totals"] == {"X": 601, "Y": 400} and sum(out["totals"].values()) == 1001


def test_allocating_the_same_inputs_records_nothing_new(allocated):
    n = AllocRun.objects.count()
    again = allocated.post("/api/ops/allocate").json()
    assert again["new_runs"] == 0 and AllocRun.objects.count() == n


def test_new_input_makes_a_new_run_and_marks_the_old_one_stale(allocated):
    old = {r.period: r.id for r in service.latest_runs()}
    allocated.post("/api/ops/legacy-writes")
    LegacyUsage.objects.filter(legacy_id="U0002").update(plays_raw="999")
    allocated.post("/api/ops/sync")
    assert all(service.is_stale(r) for r in service.latest_runs() if r.period.month == 8)
    again = allocated.post("/api/ops/allocate").json()
    assert again["new_runs"] >= 1
    assert {r.period: r.id for r in service.latest_runs()} != old


def test_parity_shows_the_old_rounding_drift(allocated):
    p = allocated.get("/api/ops/parity").json()
    assert p["new_drift_cents"] == 0
    assert any(row["diff_cents"] != 0 for row in p["owners"])


def test_scale_run_adds_up():
    out = service.scale(5000)
    assert out["adds_up"] is True and out["usage_rows"] == 5000
