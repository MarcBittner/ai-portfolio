from datetime import date, timedelta

import pytest

from fouraudits.engine import add_months, assess, cells, descoped, moved, pulls, short_of, slices, working_day
from fouraudits.model import Book
from fouraudits.sample import FRIDAY, FRIDAY_AS_OF, sample, with_evidence

D = date.fromisoformat
ALL = ["soc2", "iso", "fedramp", "cmmc"]


def control(**over):
    base = {"id": "mfa", "name": "MFA", "measure": "Accounts behind MFA", "unit": "%", "more_is_better": True, "systems": ["corp"],
            "tests": {"cmmc": {"ref": "3.5.3", "limit": 100, "window": 90}}, "fix_days": 30, "hours": 2, "risk": "high", "points": 5}
    return base | over


def book(controls, evidence=(), scope=ALL, as_of="2027-01-04", **dates):
    when = {"soc2": "2027-06-30", "iso": "2027-04-12", "fedramp": "2027-03-15", "cmmc": "2027-02-22"} | dates
    return Book.model_validate({
        "as_of": as_of, "controls": controls,
        "regimes": [{"id": r, "name": r, "date": when[r]} | ({"start": "2026-07-01"} if r == "soc2" else {}) for r in ALL],
        "systems": [{"id": "corp", "name": "Corporate", "owner": "IT", "scope": scope}, {"id": "build", "name": "Build", "owner": "Infra", "scope": scope}],
        "evidence": [{"control": c, "system": s, "date": d, "value": v} for c, s, d, v in evidence]})


def state(b, regime, control_id="mfa"):
    return cells(b)[control_id, regime]["state"]


def test_months_and_slices():
    assert add_months(D("2026-11-30"), 3) == D("2027-02-28")
    assert slices(D("2026-07-01"), D("2027-02-15"), 3) == [
        (D("2026-07-01"), D("2026-09-30")), (D("2026-10-01"), D("2026-12-31")), (D("2027-01-01"), D("2027-02-15"))]


class TestPointInTime:
    def test_a_passing_reading_counts_only_while_it_is_fresh_on_the_day(self):
        # 90 days before 22 February 2027 is 24 November 2026.
        assert state(book([control()], [("mfa", "corp", "2026-11-24", 100)]), "cmmc") == "ok"
        assert state(book([control()], [("mfa", "corp", "2026-11-23", 100)]), "cmmc") == "collect"

    def test_a_failing_reading_needs_a_fix_that_is_ready_in_time(self):
        late = [("mfa", "corp", "2026-12-20", 92)]
        # 4 January plus 49 days is 22 February, the day itself.
        assert state(book([control(fix_days=49)], late), "cmmc") == "fix"
        assert state(book([control(fix_days=50)], late), "cmmc") == "open"

    def test_the_newest_reading_decides(self):
        assert state(book([control()], [("mfa", "corp", "2026-12-01", 100), ("mfa", "corp", "2026-12-20", 92)]), "cmmc") == "fix"

    def test_nobody_looked(self):
        assert state(book([control()]), "cmmc") == "unknown"

    def test_the_weakest_system_decides(self):
        b = book([control(systems=["corp", "build"])], [("mfa", "corp", "2026-12-20", 100), ("mfa", "build", "2026-12-20", 40)])
        assert state(b, "cmmc") == "fix"

    def test_kept_logs_cannot_be_hurried(self):
        logs = control(id="logs", grows_daily=True, fix_days=1, unit="days", tests={"fedramp": {"ref": "AU-11", "limit": 365, "window": 90}})
        # 300 days on 20 December grow to 365 on 23 February, three weeks before 15 March; 279 reach it on 16 March, one day late.
        assert state(book([logs], [("logs", "corp", "2026-12-20", 300)]), "fedramp", "logs") == "fix"
        assert state(book([logs], [("logs", "corp", "2026-12-20", 280)]), "fedramp", "logs") == "fix"
        assert state(book([logs], [("logs", "corp", "2026-12-20", 279)]), "fedramp", "logs") == "open"

    def test_half_a_day_short_is_still_short(self):
        logs = control(id="logs", grows_daily=True, unit="days", tests={"fedramp": {"ref": "AU-11", "limit": 365, "window": 90}})
        # 364.6 on 4 January passes 365 only on the 5th.
        assert cells(book([logs], [("logs", "corp", "2027-01-04", 364.6)]))["logs", "fedramp"]["systems"][0]["windows"][0].ready == D("2027-01-05")


class TestPeriod:
    review = control(id="review", tests={"soc2": {"ref": "CC6.2", "limit": 100, "window": 3}})

    def test_a_quarter_without_a_test_cannot_be_made_good(self):
        b = book([self.review], [("review", "corp", "2026-08-10", 100), ("review", "corp", "2027-01-04", 100)])
        cell = cells(b)["review", "soc2"]
        assert [w.state for w in cell["systems"][0]["windows"]] == ["ok", "missed", "ok", "collect"]
        assert cell["consequence"] == "Stays in the report as an exception"

    def test_a_bad_reading_stays_even_when_a_good_one_follows(self):
        b = book([self.review], [("review", "corp", "2026-08-10", 80), ("review", "corp", "2026-09-10", 100), ("review", "corp", "2026-11-10", 100)])
        assert [w.state for w in cells(b)["review", "soc2"]["systems"][0]["windows"]][:2] == ["missed", "ok"]


class TestVerdict:
    def test_five_points_may_not_wait_on_a_plan_but_one_point_may(self):
        late = [("mfa", "corp", "2026-12-20", 92)]
        no = short_of(book([control(fix_days=90)], late), "cmmc")
        assert (no["go"], no["score"], no["blockers"]) == ("no", 105, ["mfa"])
        plan = short_of(book([control(fix_days=90, points=1)], late), "cmmc")
        assert (plan["go"], plan["score"]) == ("plan", 109)
        assert short_of(book([control(fix_days=90, points=3, plan_exempt=True)], late), "cmmc")["go"] == "plan"

    def test_a_plan_needs_88_of_110_points(self):
        b = book([control(fix_days=90, points=1)], [("mfa", "corp", "2026-12-20", 92)])
        assert short_of(b.model_copy(update={"points_lost_elsewhere": 21}), "cmmc")["go"] == "plan"
        assert short_of(b.model_copy(update={"points_lost_elsewhere": 22}), "cmmc")["go"] == "no"

    def test_a_plan_item_must_be_closed_within_180_days(self):
        late = [("mfa", "corp", "2026-12-20", 92)]
        # 22 February plus 180 days is 21 August, 229 days after 4 January.
        assert short_of(book([control(fix_days=229, points=1)], late), "cmmc")["go"] == "plan"
        b = book([control(fix_days=230, points=1)], late)
        assert short_of(b, "cmmc")["blockers"] == ["mfa"]
        assert "after the 180 days" in cells(b)["mfa", "cmmc"]["consequence"]

    def test_a_fix_that_lands_on_the_day_is_named(self):
        late = [("mfa", "corp", "2026-12-20", 92)]
        assert short_of(book([control(fix_days=49)], late), "cmmc")["spare"] == {"days": 0, "controls": ["mfa"]}
        assert short_of(book([control(fix_days=39)], late), "cmmc")["spare"]["days"] == 10

    def test_an_audit_is_not_called_ready_while_nobody_has_looked(self):
        assert short_of(book([control()]), "cmmc")["go"] == "unseen"

    def test_an_open_high_risk_stops_fedramp_and_a_moderate_one_goes_on_the_plan(self):
        tests, late = {"fedramp": {"ref": "IA-2", "limit": 100, "window": 90}}, [("mfa", "corp", "2026-12-20", 92)]
        assert short_of(book([control(fix_days=90, tests=tests)], late), "fedramp")["go"] == "no"
        assert short_of(book([control(fix_days=90, tests=tests, risk="moderate")], late), "fedramp")["go"] == "plan"


class TestOptions:
    b = book([control(systems=["corp", "build"], fix_days=60)], [("mfa", "corp", "2026-12-20", 100), ("mfa", "build", "2026-12-20", 40)])

    def test_each_way_out_lets_the_audit_go_ahead(self):
        found = {o["kind"]: o for o in next(v for v in assess(self.b)["verdicts"] if v["regime"] == "cmmc")["options"]}
        assert found["scope"]["system"] == "build"
        # Ready on 5 March, a Friday; the first Monday after it is the 8th, two weeks after 22 February.
        assert (found["date"]["day"], found["date"]["weeks"]) == (D("2027-03-08"), 2)
        assert found["faster"]["fixes"] == [{"control": "mfa", "days": 49, "planned": 60}]
        assert short_of(descoped(self.b, "cmmc", "build"), "cmmc")["go"] != "no"
        assert short_of(moved(self.b, "cmmc", D("2027-03-01")), "cmmc")["go"] == "no"


    def test_a_system_the_audit_is_about_is_never_offered_as_a_way_out(self):
        systems = [s.model_copy(update={"core": ["cmmc"]}) if s.id == "build" else s for s in self.b.systems]
        found = next(v for v in assess(self.b.model_copy(update={"systems": systems}))["verdicts"] if v["regime"] == "cmmc")["options"]
        assert {o["kind"] for o in found} == {"date", "faster"}


class TestCalendar:
    four = {"soc2": {"ref": "CC6.1", "limit": 95, "window": 3}, "iso": {"ref": "A.8.5", "limit": 95, "window": 180},
            "fedramp": {"ref": "IA-2", "limit": 100, "window": 90}, "cmmc": {"ref": "3.5.3", "limit": 100, "window": 60}}

    def test_one_export_serves_every_audit_whose_window_is_open(self):
        # From 4 January: CMMC until 22 Feb, FedRAMP until 15 Mar, SOC 2 until 31 Mar, ISO until 12 Apr; then SOC 2 again Apr to Jun.
        b = book([control(tests=self.four)], [("mfa", "corp", "2026-09-01", 100)])
        got = pulls(b, cells(b))
        assert (got["separate"], got["shared"]) == (5, 2)
        assert got["list"][0]["serves"] == ["cmmc", "fedramp", "iso", "soc2"]
        assert got["list"][0]["day"] == D("2027-02-15")
        assert got["list"][1]["serves"] == ["soc2"]

    def test_nothing_is_collected_before_the_fix_is_in_place(self):
        b = book([control(tests=self.four, fix_days=40)], [("mfa", "corp", "2026-12-20", 97)])
        first = pulls(b, cells(b))["list"][0]
        assert first["from"] == D("2027-01-04") + timedelta(days=40)

    def test_no_smaller_set_of_dates_exists(self):
        b = book([control(tests=self.four | {"cmmc": {"ref": "x", "limit": 1, "window": 10}, "iso": {"ref": "x", "limit": 1, "window": 5}})],
                 [("mfa", "corp", "2026-09-01", 100)])
        t = cells(b)
        spans = [(max(w.first, b.as_of), w.last) for r in ALL for w in t["mfa", r]["systems"][0]["windows"] if w.state == "collect"]
        chosen = [p["day"] for p in pulls(b, t)["list"]]
        assert all(any(a <= d <= z for d in chosen) for a, z in spans)
        days = [b.as_of + timedelta(days=n) for n in range(180)]
        assert not any(all(a <= d <= z for a, z in spans) for d in days)
        pairs = any(all(a <= d <= z or a <= e <= z for a, z in spans) for d in days for e in days[::1])
        assert len(chosen) == (2 if pairs else 3)

    def test_two_audits_do_not_share_an_export_on_the_day_of_the_first(self):
        # FedRAMP opens on 21 February, one day before CMMC is assessed. One export on the 22nd would leave no room.
        tests = {"cmmc": self.four["cmmc"], "fedramp": self.four["fedramp"] | {"window": 22}}
        b = book([control(tests=tests)], [("mfa", "corp", "2026-09-01", 100)])
        assert [(p["day"], p["serves"]) for p in pulls(b, cells(b))["list"]] == [(D("2027-02-15"), ["cmmc"]), (D("2027-03-08"), ["fedramp"])]

    def test_working_days(self):
        assert working_day(D("2027-01-04"), D("2027-02-20")).weekday() < 5
        assert working_day(D("2027-01-09"), D("2027-01-10")) == D("2027-01-09")


@pytest.mark.parametrize("bad", [
    {"as_of": "2027-03-01"}, {"evidence": [{"control": "mfa", "system": "corp", "date": "2027-02-01", "value": 1}]},
    {"evidence": [{"control": "vpn", "system": "corp", "date": "2026-02-01", "value": 1}]},
    {"evidence": [{"control": "mfa", "system": "corp", "date": "2026-02-01", "value": 960}]}])
def test_a_book_that_makes_no_sense_is_refused(bad):
    with pytest.raises(ValueError):
        Book.model_validate(book([control()]).model_dump() | bad)


class TestSample:
    monday = sample()
    friday = with_evidence(monday, FRIDAY, FRIDAY_AS_OF)

    @staticmethod
    def go(b):
        return {v["regime"]: v for v in assess(b)["verdicts"]}

    def test_monday(self):
        v = self.go(self.monday)
        assert {r: x["go"] for r, x in v.items()} == {"soc2": "plan", "iso": "yes", "fedramp": "plan", "cmmc": "no"}
        assert v["cmmc"]["blockers"] == ["mfa"]
        assert v["soc2"]["short"] == ["review"]
        assert v["fedramp"]["short"] == ["logs"]

    def test_one_failure_on_friday_means_something_else_in_each_audit(self):
        v = self.go(self.friday)
        assert v["fedramp"]["blockers"] == ["crypto"]
        assert "crypto" in v["cmmc"]["short"] and "crypto" not in v["cmmc"]["blockers"]
        assert "crypto" not in v["soc2"]["short"] + v["iso"]["short"]
        date_ = next(o for o in v["fedramp"]["options"] if o["kind"] == "date")
        assert (date_["day"], date_["short"]) == (D("2027-03-22"), [])
