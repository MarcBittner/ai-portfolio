from datetime import date

import pytest

from relcal.model import Calendar, Client, Release, load


def day(text):
    return date.fromisoformat(text)


def client(name="A", weekday=3, **kw):
    return Client(name=name, weekday=weekday, start_hour=kw.pop("start_hour", 21), end_hour=kw.pop("end_hour", 3), **kw)


def release(key, ready="2027-01-11", days=(2, 1), old="2027-01-21", contract="2027-03-31", **kw):
    return Release(key=key, name=f"Release {key}", team=key, client=kw.pop("client", "A"), ready=day(ready),
                   system_days=days[0], acceptance_days=days[1], old_date=day(old), contract=day(contract),
                   backout_plan=kw.pop("backout_plan", "redeploy"), install_hours=kw.pop("install_hours", 1),
                   check_hours=1, backout_hours=1, **kw)


def calendar(*releases, clients=None, today="2027-01-11", holidays=()):
    clients = clients or [client()]
    return Calendar(today=day(today), holidays=frozenset(day(h) for h in holidays),
                    clients={c.name: c for c in clients}, releases=tuple(releases))


@pytest.fixture(scope="session")
def sample():
    return load()
