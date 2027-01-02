"""The bill, worked out by hand. Month = 730 hours, two servers per database."""

import pytest

from splitpicker import plan


def test_a_steady_client_is_cheapest_on_a_fixed_size():
    # Busiest hour 3.0 processors, limit 60 %: 5 processors needed, so db.r8g.2xlarge (8 processors, 64 GiB).
    #   Standard:  servers 2 x 1.104 x 730 = 1611.84
    #              storage 100 GB x 0.10   =   10.00
    #              reads and writes 60 million x 0.20 = 12.00      total 1633.84
    #   I/O-Optimized: 2 x 1.436 x 730 = 2096.56, storage 22.50    total 2119.06
    #   Serverless: units 1.0 x 4 / 0.6 -> 7.0 and 3.0 x 4 / 0.6 -> 20.0, average 13.5
    #              2 x 13.5 x 0.12 x 730 = 2365.20, + 10 + 12      total 2387.20
    got = plan.price_database([1.0, 3.0], memory_gib=10, stored_gb=100, reads=50e6, writes=10e6)
    assert (got.way, got.plan, got.size) == ("fixed", "standard", "db.r8g.2xlarge")
    assert (got.servers, got.storage, got.traffic) == pytest.approx((1611.84, 10.0, 12.0))
    assert got.total == pytest.approx(1633.84)


def test_a_quiet_client_with_many_reads_is_cheapest_serverless_without_read_charges():
    # Nine hours at 0.1 processors, one at 1.2. Data in daily use 1 GiB: smallest size 1 / (0.75 x 2) -> 1.0.
    #   Units: nine x 1.0 (the smallest size), one x 1.2 x 4 / 0.6 = 8.0: average 1.7
    #   I/O-Optimized serverless: 2 x 1.7 x 0.16 x 730 = 397.12, storage 10 x 0.225 = 2.25   total 399.37
    #   Standard serverless:      2 x 1.7 x 0.12 x 730 = 297.84 + 1.00 + 400.00             total 698.84
    #   Fixed db.r8g.large, I/O-Optimized: 2 x 0.359 x 730 = 524.14 + 2.25                  total 526.39
    got = plan.price_database([0.1] * 9 + [1.2], memory_gib=1, stored_gb=10, reads=2000e6, writes=0)
    assert (got.way, got.plan) == ("serverless", "optimized")
    assert got.total == pytest.approx(399.37)


def test_clients_busy_at_different_hours_share_one_size():
    morning, evening = [4.0, 0.5], [0.5, 4.0]
    together = plan.peak_of_sum([morning, evening])
    assert together == 4.5
    assert max(morning) + max(evening) == 8.0
    assert plan.smallest_size(together, 10)["name"] == "db.r8g.2xlarge"
    assert plan.smallest_size(8.0, 10)["name"] == "db.r8g.4xlarge"


def test_an_hour_marked_as_spread_is_not_a_peak():
    assert plan.peak_of_sum([[1.0, 9.0, 2.0]], marked={1}) == 2.0


def test_size_exactly_at_a_limit_and_just_over_it():
    assert plan.smallest_size(1.2, 12)["name"] == "db.r8g.large"  # 60 % of 2 processors, 75 % of 16 GiB
    assert plan.smallest_size(1.2001, 12)["name"] == "db.r8g.xlarge"
    assert plan.smallest_size(1.2, 12.01)["name"] == "db.r8g.xlarge"
    assert plan.smallest_size(38.4, 384)["name"] == "db.r8g.16xlarge"
    assert plan.smallest_size(38.41, 1) is None


def test_the_smallest_serverless_size_holds_the_data_in_daily_use():
    assert plan.units([0.0], memory_gib=60) == [40.0]
    assert plan.units([0.0], memory_gib=60.1) == [40.5]
