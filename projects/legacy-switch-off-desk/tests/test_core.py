import pytest

from switchoff.plan import build_or_buy, dependents, plan

GOOD = {"version": "v1", "owner": "Member platform", "documented": True}
ALL = {"dates", "dupes", "lapsed"}


def run(**kw):
    return plan(**{"system": "member", "version": "", "owner": "", "documented": False, "moved": [], "fixed": [], "teams": 2} | kw)


def test_untouched_system_is_blocked_and_every_blocker_is_named():
    p = run()
    assert not p["allowed"]
    assert len(p["blockers"]) == 1 + 6 + 1
    assert "607 records" in p["blockers"][-1]


def test_only_all_three_conditions_allow_switching_off():
    everything = {**GOOD, "moved": dependents("member"), "fixed": list(ALL)}
    assert run(**everything)["allowed"]
    assert not run(**everything | {"moved": dependents("member")[1:]})["allowed"]
    assert not run(**everything | {"fixed": ["dates"]})["allowed"]


def test_nothing_moves_to_an_unpublished_api():
    with pytest.raises(ValueError, match="no owner"):
        run(**GOOD | {"owner": " ", "moved": ["claims-member"]})


def test_screen_scraping_moves_first_and_more_teams_finish_sooner():
    assert dependents("member")[0] == "claims-member"
    assert run(teams=1)["weeks"] == 25
    assert run(teams=2)["weeks"] < 25


def test_unknown_names_are_refused_with_the_field():
    for kw, field in (({"system": "ledger"}, "system"), ({**GOOD, "moved": ["ledger-billing"]}, "moved"), ({"fixed": ["cents"]}, "fixed")):
        with pytest.raises(ValueError, match=f"^{field}:"):
            run(**kw)


def test_build_or_buy_reports_the_year_the_answer_changes():
    r = build_or_buy(36, 4, 3500, 18, 180000, 250000, 5)
    assert r["build"][0] == 594720 and r["buy"][0] == 430000
    assert r["cheaper"] == "build" and r["changes_in_year"] == 3
