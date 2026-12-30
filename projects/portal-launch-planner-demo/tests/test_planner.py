import itertools

import pytest
from fastapi.testclient import TestClient

from planner import core
from planner.api import app

ORDER = list(core.PARTNERS)
client = TestClient(app)


def test_best_mix_puts_every_partner_on_time_where_neither_extreme_does():
    res = client.post("/api/best", json={"order": ORDER, "engineers": 5, "reserve": 30}).json()
    assert res["on_time"] == 5
    assert core.plan(ORDER, [], 5, 30)["on_time"] < 5
    assert core.plan(ORDER, list(core.CAPS), 5, 30)["on_time"] < 5


def test_best_is_no_worse_than_any_of_the_64_mixes():
    _, best = core.best(ORDER, 4, 30)
    for n in range(len(core.CAPS) + 1):
        for mix in itertools.combinations(core.CAPS, n):
            r = core.plan(ORDER, mix, 4, 30)
            assert (-best["on_time"], best["weeks_late"]) <= (-r["on_time"], r["weeks_late"])


def test_shared_part_is_built_once_and_one_offs_add_upkeep():
    shared = core.plan(ORDER, ["brand"], 5, 30)
    assert [r["id"] for r in shared["rows"] if "Partner branding" in r["builds"]] == ["harbor"]
    assert shared["copies"] == core.plan(ORDER, [], 5, 30)["copies"] - 5


def test_first_partner_by_hand():
    # 5 own + 2 + 3 + 4 = 14 engineer-weeks at 3.5 a week = week 4
    first = core.plan(ORDER, [], 5, 30)["rows"][0]
    assert (first["work"], first["launch"], first["late"]) == (14, 4, 0)


@pytest.mark.parametrize("change", [{"order": ORDER[:-1]}, {"shared": ["nope"]}, {"engineers": 0}])
def test_bad_input_is_refused(change):
    body = {"order": ORDER, "shared": [], "engineers": 5, "reserve": 30, **change}
    assert client.post("/api/plan", json=body).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Portal launch planner" in client.get("/").text
