from datetime import date

import pytest

from suitresponse.rules import answer_deadline, next_business_day, sol_expired, sol_expiry


@pytest.mark.parametrize(
    "served,state,method,expected,days",
    [
        # Dec 2 2026 + 30 = Fri Jan 1 2027 (holiday) -> Sat, Sun -> Mon Jan 4
        ("2026-12-02", "CA", "personal", "2027-01-04", 30),
        # Nov 2 2026 (Mon) + 20 = Sun Nov 22 -> Mon Nov 23
        ("2026-11-02", "NY", "personal", "2026-11-23", 20),
        # Dec 4 2026 + 20 + 5 mail = Mon Dec 29
        ("2026-12-04", "FL", "mail", "2026-12-29", 25),
        # Nov 5 2026 + 28 = Thu Dec 3
        ("2026-11-05", "OH", "personal", "2026-12-03", 28),
        # Dec 1 2026 + 21 + 10 substitute = Sun Jan 1... Dec 1 + 31 = Jan 1 2027 (holiday) -> Jan 4
        ("2026-12-01", "TX", "substitute", "2027-01-04", 31),
        # Nov 6 2026 + 20 = Thu Nov 26 (Thanksgiving) -> Fri Nov 27
        ("2026-11-06", "WA", "personal", "2026-11-27", 20),
    ],
)
def test_answer_deadline(served, state, method, expected, days):
    d, n = answer_deadline(date.fromisoformat(served), state, method)
    assert d.isoformat() == expected and n == days


def test_weekend_and_holiday_roll():
    assert next_business_day(date(2026, 12, 25)).isoformat() == "2026-12-28"
    assert next_business_day(date(2026, 12, 23)).isoformat() == "2026-12-23"


def test_sol_boundary_and_leap_day():
    assert sol_expiry(date(2021, 3, 14), "CA") == date(2025, 3, 14)
    assert sol_expired(date(2021, 3, 14), date(2025, 3, 15), "CA")
    assert not sol_expired(date(2021, 3, 14), date(2025, 3, 14), "CA")
    assert sol_expiry(date(2020, 2, 29), "CA") == date(2024, 2, 29)
    assert sol_expiry(date(2020, 2, 29), "NY") == date(2026, 2, 28)
