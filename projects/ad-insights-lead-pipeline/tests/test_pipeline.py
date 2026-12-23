import pytest
from fastapi.testclient import TestClient

from adpipe import source
from adpipe.api import app
from adpipe.pipeline import fetch, run_pipeline


def log():
    return {"pages": 0, "retries": [], "waited_s": 0}


def test_fetch_pages_through_every_row():
    seen = log()
    rows = fetch(source.AdsApi(as_of=5), 0, 4, seen)
    assert len({(r["date_start"], r["ad_id"]) for r in rows}) == 5 * len(source.ADS)
    assert seen["pages"] == 4


def test_rate_limits_and_server_errors_are_retried_without_changing_the_result():
    clean = run_pipeline(14, 3)
    faulty = run_pipeline(14, 3, rate_limit=True)
    assert faulty["log"]["retries"] and faulty["log"]["waited_s"] >= 30
    assert faulty["days"] == clean["days"]


def test_the_rate_limit_fault_shows_even_on_a_one_page_load():
    assert len(run_pipeline(14, 1, rate_limit=True)["log"]["retries"]) == 2


def test_fetch_gives_up_after_the_attempt_limit():
    class Down:
        def insights(self, *_):
            raise source.ServerError("500")

    with pytest.raises(RuntimeError, match="gave up"):
        fetch(Down(), 0, 0, log())


def test_short_window_leaves_past_days_stale_and_seven_days_does_not():
    one, three, seven = (run_pipeline(14, w)["totals"] for w in (1, 3, 7))
    assert one["missing"] > three["missing"] > seven["missing"] == 0
    assert one["cpl_stored"] > one["cpl_now"]


def test_reloading_a_day_upserts_instead_of_duplicating():
    result = run_pipeline(14, 7)
    assert result["totals"]["stored"] == result["totals"]["now"]
    assert len(result["days"]) == 14


def test_renamed_field_is_quarantined_and_reported():
    result = run_pipeline(14, 3, renamed_field=True)
    assert result["log"]["quarantined"] == len(source.ADS)
    failed = {c["name"] for c in result["checks"] if not c["ok"]}
    assert {"Schema contract", "Freshness"} <= failed


def test_double_firing_pixel_does_not_change_conversions():
    clean, doubled = run_pipeline(14, 7), run_pipeline(14, 7, double_fire=True)
    assert clean["adsets"] == doubled["adsets"]
    assert clean["checks"][-1]["detail"] != doubled["checks"][-1]["detail"]


def test_cheapest_leads_are_not_the_cheapest_qualified_leads():
    adsets = run_pipeline(14, 7)["adsets"]
    cheapest = next(a for a in adsets if a["cpl_rank"] == 1)
    assert cheapest is adsets[-1]


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert "Meta keeps changing" in client.get("/").text
    assert client.get("/api/pipeline?runs=28&window=7").status_code == 200
    assert client.get("/api/pipeline?window=8").status_code == 422
