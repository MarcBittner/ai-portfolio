"""The 256 splits, on both prepared sets of clients."""

import itertools
import math
from pathlib import Path

import pytest

from splitpicker import plan, usage

DATA = Path(usage.__file__).parent / "data"


@pytest.fixture(scope="module")
def main():
    return plan.Planner(usage.load(DATA / "main"))


@pytest.fixture(scope="module")
def even():
    return plan.Planner(usage.load(DATA / "even"))


def names(planner, moved):
    return [c["name"] for c in planner.platform.clients if c["slug"] in moved]


def test_moving_the_largest_client_raises_the_bill_and_the_best_move_is_another(main):
    today = main.today.total
    best = main.best()
    largest = main.largest()
    assert names(main, best.moved) == ["Lakeside"]
    assert names(main, {largest}) == ["Northfield"]
    assert best.total < today - 3000
    assert main.split({largest}).total > today + 1000
    assert 17_000 < today < 20_000


def slow_total(platform, moved):
    """The same sum written out the long way, to check the fast one."""
    month, hours = 730, len(platform.server)
    sizes = [(2, 16, 0.276, 0.359), (4, 32, 0.552, 0.718), (8, 64, 1.104, 1.436), (16, 128, 2.208, 2.872),
             (32, 256, 4.416, 5.744), (64, 512, 8.832, 11.488)]

    def database(users, memory, stored):
        cpu = [sum(platform.use[u]["cpu"][h] for u in users) for h in range(hours)]
        millions = sum(sum(platform.use[u]["reads"]) + sum(platform.use[u]["writes"]) for u in users)
        millions *= month / hours / 1e6
        peak = max(cpu[h] for h in range(hours) if h not in platform.marked)
        smallest = math.ceil(max(0.5, memory / 1.5) * 2) / 2
        billed = [max(smallest, math.ceil(c * 4 / 0.6 * 2 - 1e-9) / 2) for c in cpu]
        prices = []
        for plan_index, (unit, gb, io) in enumerate([(0.12, 0.10, 0.20), (0.16, 0.225, 0.0)]):
            rest = stored * gb + millions * io
            for processors, gib, *hourly in sizes:
                if peak <= 0.6 * processors and memory <= 0.75 * gib:
                    prices.append(2 * hourly[plan_index] * month + rest)
                    break
            if max(billed) <= 256:
                prices.append(2 * unit * sum(billed) / hours * month + rest)
        return min(prices)

    by_slug = {c["slug"]: c for c in platform.clients}
    stay = [s for s in by_slug if s not in moved]
    total = database(stay + [platform.nobody], platform.nobody_memory + sum(by_slug[s]["memory_gib"] for s in stay),
                     platform.shared_data_gb + sum(by_slug[s]["stored_gb"] for s in stay))
    for s in moved:
        total += database([s], by_slug[s]["memory_gib"], by_slug[s]["stored_gb"]) + 250
    return total


def test_all_256_splits_against_the_slow_calculation(main):
    slugs = [c["slug"] for c in main.platform.clients]
    splits = [set(c) for n in range(9) for c in itertools.combinations(slugs, n)]
    assert len(splits) == 256
    for moved in splits:
        assert main.split(moved).total == pytest.approx(slow_total(main.platform, moved), abs=8), moved


def test_the_second_set_of_clients_answers_nobody(even):
    assert even.best().moved == frozenset()
    slugs = [c["slug"] for c in even.platform.clients]
    dearer = [m for n in range(1, 9) for m in itertools.combinations(slugs, n)
              if even.split(set(m)).total > even.today.total]
    assert len(dearer) == 255


def test_a_move_without_a_smaller_server_saves_nothing_there(main):
    northfield = main.split({"northfield"})
    assert northfield.shared.size == main.today.shared.size
    assert northfield.shared.servers == main.today.shared.servers
    assert "so nothing is saved on its servers" in main.why(frozenset(), "northfield")


def test_deleting_rows_alone_lowers_no_storage_cost(main):
    dropped = main.split({"lakeside"})
    deleted = main.split({"lakeside"}, rows="deleted")
    assert deleted.shared.stored_gb == main.today.shared.stored_gb
    assert deleted.lines()["shared_storage"] >= main.today.lines()["shared_storage"] * 0.4
    assert dropped.shared.stored_gb == main.today.shared.stored_gb - 1300
    assert deleted.total > dropped.total


def test_all_clients_moved_keeps_one_small_shared_database_for_the_nightly_job(main):
    everyone = main.split({c["slug"] for c in main.platform.clients})
    assert everyone.shared.total > 0
    assert everyone.shared.servers < main.today.shared.servers / 5
    assert everyone.lines()["work"] == 8 * 250


def test_shares_of_todays_bill_add_up_to_it_with_the_nightly_job_on_its_own_row(main):
    shares = main.shares()
    assert sum(shares.values()) == main.today.rounded_total()
    assert shares["nightly_job"] > 0


def test_a_move_is_proposed_only_if_it_earns_its_one_time_sum_back_in_a_year(main):
    best = main.best()
    one_time = main.one_time(best.moved)
    assert one_time > 0
    assert one_time <= 12 * (main.today.total - best.total)
    assert main.weeks_to_earn_back(best.moved) == math.ceil(
        one_time / ((main.today.rounded_total() - best.rounded_total()) * 12 / 52))
