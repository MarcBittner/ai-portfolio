import pytest
from fastapi.testclient import TestClient

from changegate import gate, models, source
from changegate.app import app

TODAY = gate.build(source.base(), gate.silver_sql())


def test_today_publishes():
    assert TODAY["published"] and not TODAY["errors"]


@pytest.mark.parametrize("change", ["cents", "hardship", "rename", "address"])
def test_breaking_change_is_held_and_reports_keep_last_good_numbers(change):
    out = gate.run(change)
    assert not out["published"]
    assert out["live"] == TODAY["gold"]


@pytest.mark.parametrize("change", list(source.CHANGES))
def test_repair_publishes(change):
    assert gate.run(change, fixed=True)["published"]


@pytest.mark.parametrize("change", ["cents", "rename", "address"])
def test_repair_gives_the_same_numbers_as_today(change):
    assert gate.run(change, fixed=True)["live"] == TODAY["gold"]


def test_untested_cents_would_have_overstated_funding():
    out = gate.run("cents")
    assert out["unchecked"]["gold_funded_by_month"][-1]["funded_usd"] > 50 * TODAY["gold"]["gold_funded_by_month"][-1]["funded_usd"]


def test_untested_hardship_would_have_understated_late_rate():
    out = gate.run("hardship")
    before = sum(r["late_pct"] for r in out["today"]["gold_late_rate_by_state"])
    assert sum(r["late_pct"] for r in out["unchecked"]["gold_late_rate_by_state"]) < before


def test_lineage_names_models_that_read_the_column():
    for silver, golds, _ in models.LINEAGE.values():
        if silver:
            column = silver.split(".")[1]
            assert golds and all(column in models.GOLD[g] for g in golds)


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "Source change gate" in c.get("/").text
    assert len(c.get("/api/start").json()["changes"]) == len(source.CHANGES)
    assert c.get("/api/run/cents").json()["published"] is False
    assert c.get("/api/run/nope").status_code == 404
