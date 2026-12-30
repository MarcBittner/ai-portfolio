from datetime import date

from fastapi.testclient import TestClient

from firmcut.api import app
from firmcut.plan import earliest_cutover, season

c = TestClient(app)
ALL = ["copy-biz", "access-audit", "mfa", "way_back"]


def run(**body):
    r = c.post("/api/state", json=body)
    assert r.status_code == 200
    return r.json()


def test_nogo_until_every_item_is_closed():
    assert not run()["go"]
    assert [b["id"] for b in run()["blockers"]] == ALL
    for left_out in ALL:
        assert not run(fixed=[k for k in ALL if k != left_out])["go"]
    assert run(fixed=ALL)["go"]


def test_filing_season_date_is_refused():
    s = run(cutover="2027-09-10", fixed=ALL)
    assert not s["go"] and s["blockers"][0]["id"] == "season"


def test_season_limits():
    assert season(date(2027, 1, 15)) and season(date(2027, 4, 18)) and season(date(2027, 10, 18))
    assert not season(date(2027, 1, 14)) and not season(date(2027, 4, 19)) and not season(date(2027, 10, 19))
    assert earliest_cutover(date(2027, 9, 1)) == date(2027, 10, 22)


def test_slip_on_the_longest_chain_moves_the_finish():
    base, late = run(), run(slips={"devices": 15})
    assert late["ready"] > base["ready"] and late["earliest"] > base["earliest"]
    assert run(slips={"payroll": 1})["ready"] == base["ready"]
    assert "15 working days late" in late["report"]


def test_date_before_the_work_ends_is_refused():
    s = run(cutover="2027-04-23", fixed=ALL)
    assert [b["id"] for b in s["blockers"]] == ["late"]


def test_wrong_input_is_named():
    r = c.post("/api/state", json={"slips": {"devices": -1}})
    assert r.status_code == 422 and "devices" in r.text


def test_page_and_health():
    assert c.get("/health").json() == {"status": "ok"}
    assert "Firm cutover desk" in c.get("/").text
