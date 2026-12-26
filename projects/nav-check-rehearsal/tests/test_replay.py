"""Cases worked out by hand. Each history is small enough to check with a calculator."""
import pytest

from navcheck.config import Config
from navcheck.feeds import InputError, load_history
from navcheck.replay import History

LITERAL = {"tolerance_bps": {"default": 50, "by_asset_class": {}}, "distributions": "ignore",
               "when_input_missing": "pass", "unchanged_nav_days": 0}


def cfg(**over) -> Config:
    return Config.model_validate({**LITERAL, **over})


def history(nav, bench, dist="", errors="", asset_class="Bond"):
    """nav and bench are 'day value' lines for one fund, day being the day of November 2026."""
    def rows(text, extra=""):
        return "".join(f"2026-11-{d:0>2},Fund A,{extra}{v}\n" for d, v in (x.split() for x in text.split(";") if x))
    return History(load_history(
        "nav_date,fund,asset_class,nav_per_share\n" + rows(nav, asset_class + ","),
        "nav_date,fund,benchmark_level\n" + rows(bench),
        "ex_date,fund,amount_per_share\n" + rows(dist),
        "nav_date,fund,corrected_nav,cause\n" + errors))


def outcomes(h, c):
    return {r["nav_date"][-2:]: r["outcome"] for r in h.replay(c).rows}


def test_exactly_on_the_tolerance_passes_and_just_over_does_not():
    # 10.00 to 10.05 is 50.0 bps. 10.05 to 10.1004 is 0.0504 / 10.05 = 50.149 bps.
    h = history("2 10.00;3 10.05;4 10.1004", "2 100;3 100;4 100")
    rows = h.replay(cfg()).rows
    assert [r["difference_bps"] for r in rows] == [None, 50.0, pytest.approx(50.1493, abs=1e-4)]
    assert outcomes(h, cfg()) == {"02": "first day", "03": "pass", "04": "false alarm"}


def test_distribution_is_a_false_alarm_until_it_is_added_back():
    # NAV 20.00 to 19.80 is -100 bps, benchmark 100 to 100.10 is +10. Ignoring 0.20 paid: -110. Added back: -10.
    h = history("2 20.00;3 19.80", "2 100;3 100.10", dist="3 0.20")
    assert h.replay(cfg()).rows[1]["difference_bps"] == pytest.approx(-110)
    assert outcomes(h, cfg())["03"] == "false alarm"
    fixed = h.replay(cfg(distributions="add_back"))
    assert fixed.rows[1]["difference_bps"] == pytest.approx(-10)
    assert fixed.counts["false_alarms"] == 0


def test_missing_benchmark_passes_in_plain_sql_and_spoils_two_days():
    # No level on the 3rd: neither the 3rd nor the 4th has a one-day benchmark move.
    h = history("2 10.00;3 10.20;4 10.20;5 10.20", "2 100;4 100;5 100",
                errors="2026-11-03,Fund A,10.20,Wrong price\n")
    literal = h.replay(cfg())
    assert outcomes(h, cfg()) == {"02": "first day", "03": "missed", "04": "passed untested", "05": "pass"}
    assert (literal.counts["missed"], literal.counts["passed_untested"]) == (1, 2)
    held = h.replay(cfg(when_input_missing="not_tested"))
    assert outcomes(h, cfg(when_input_missing="not_tested"))["03"] == "error held"
    assert (held.counts["missed"], held.counts["held"], held.counts["not_tested"]) == (0, 1, 2)


def test_missing_nav_row_is_seen_when_another_fund_was_priced_that_day():
    nav = ("nav_date,fund,asset_class,nav_per_share\n2026-11-02,A,X,10\n2026-11-03,A,X,10\n"
           "2026-11-02,B,X,10\n2026-11-04,A,X,10\n2026-11-04,B,X,10\n")
    bench = "nav_date,fund,benchmark_level\n" + "".join(f"2026-11-0{d},{f},100\n" for d in (2, 3, 4) for f in "AB")
    h = History(load_history(nav, bench, "", ""))
    got = {(r["fund"], r["nav_date"][-2:]): r["outcome"] for r in h.replay(cfg(when_input_missing="not_tested")).rows}
    assert got[("B", "03")] == got[("B", "04")] == "not tested"
    assert got[("A", "03")] == "pass"


def test_repeated_nav_is_caught_on_the_day_asked_for():
    h = history("2 10;3 10;4 10;5 10.01", "2 100;3 100.05;4 100.10;5 100.10",
                errors="2026-11-04,Fund A,10.01,Feed stopped\n")
    assert outcomes(h, cfg())["04"] == "missed"
    assert outcomes(h, cfg(unchanged_nav_days=2)) == {"02": "first day", "03": "pass", "04": "caught", "05": "pass"}
    assert outcomes(h, cfg(unchanged_nav_days=1))["03"] == "false alarm"


def test_day_after_an_error_starts_from_the_corrected_nav():
    # 10.10 was wrong by 100 bps and corrected to 10.00. From 10.10 the next day would look like -99 bps.
    h = history("2 10;3 10.10;4 10", "2 100;3 100;4 100", errors="2026-11-03,Fund A,10.00,Wrong price\n")
    assert outcomes(h, cfg()) == {"02": "first day", "03": "caught", "04": "pass"}


def test_class_tolerance_wins_over_the_default():
    h = history("2 10;3 10.08", "2 100;3 100", asset_class="Emerging")
    assert outcomes(h, cfg())["03"] == "false alarm"
    assert outcomes(h, cfg(tolerance_bps={"default": 50, "by_asset_class": {"Emerging": 100}}))["03"] == "pass"


def test_class_name_not_in_the_nav_file_is_refused():
    # A typo here would silently fall back to the default tolerance.
    h = history("2 10;3 10.08", "2 100;3 100", asset_class="Emerging")
    with pytest.raises(InputError, match="Emergin"):
        h.replay(cfg(tolerance_bps={"default": 50, "by_asset_class": {"Emergin": 100}}))


HEAD = "nav_date,fund,asset_class,nav_per_share\n"
BENCH = "nav_date,fund,benchmark_level\n2026-11-02,A,100\n2026-11-03,A,100\n"
GOOD = HEAD + "2026-11-02,A,X,10\n2026-11-03,A,X,10\n"


@pytest.mark.parametrize("nav,bench,dist,errors,says", [
    ("", BENCH, "", "", "NAV file is empty"),
    ("a,b\n1,2\n", BENCH, "", "", "needs the columns"),
    (GOOD + "2026-11-03,A,X,11\n", BENCH, "", "", "line 4.*twice"),
    (GOOD, BENCH + "2026-11-03,A,101\n", "", "", "Benchmark file, line 4.*twice"),
    (HEAD + "2026-11-02,A,X,0\n", BENCH, "", "", "line 2.*above zero"),
    (HEAD + "2026-11-02,A,X,nan\n", BENCH, "", "", "line 2.*not a number"),
    (HEAD + "02/11/2026,A,X,10\n", BENCH, "", "", "line 2.*YYYY-MM-DD"),
    (HEAD + "2026-11-02,A,X,10\n", BENCH, "", "", "two days"),
    (GOOD.replace("03,A,X", "03,A,Y"), BENCH, "", "", "line 3.*asset class"),
    (GOOD.replace("X", "X'; DROP"), BENCH, "", "", "line 2.*characters"),
    (GOOD, BENCH, "", "nav_date,fund,corrected_nav,cause\n2026-11-09,A,10,x\n", "not in the NAV file"),
    (GOOD, BENCH, "", "nav_date,fund,corrected_nav,cause\n2026-11-02,A,10,x\n", "first day"),
    (GOOD, BENCH, "ex_date,fund,amount_per_share\n2026-11-08,A,0.1\n", "", "not in the NAV file"),
    (GOOD, BENCH, "ex_date,fund,amount_per_share\n2026-11-03,Z,0.1\n", "", "not in the NAV file"),
])
def test_bad_files_are_refused_with_the_line(nav, bench, dist, errors, says):
    with pytest.raises(InputError, match=says):
        load_history(nav, bench, dist, errors)


def test_few_rows_cannot_blow_up_into_a_huge_calendar():
    nav = HEAD + "".join(f"2026-01-01,F{i},X,10\n" for i in range(400))
    nav += "".join(f"20{y:02}-{m:02}-01,F0,X,10\n" for y in range(27, 60) for m in range(1, 13))
    with pytest.raises(InputError, match="too large"):
        load_history(nav, BENCH, "", "")


def test_too_many_asset_classes_are_refused():
    # Each class costs its own replays, and one visitor must not hold up the others.
    nav = HEAD + "".join(f"2026-11-0{d},F{i},X{i},10\n" for i in range(41) for d in (2, 3))
    with pytest.raises(InputError, match="40 asset classes"):
        load_history(nav, BENCH, "", "")
