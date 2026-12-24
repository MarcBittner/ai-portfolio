import pytest

from reprodesk import rules
from reprodesk.reports import REPORTS, Report


def report(**kw):
    base = {
        "id": "T-1", "title": "t", "team": "a", "severity": "Minor", "build": "4.2.0", "key": "qa-full",
        "question": "q", "expected": "e", "actual": "a", "seen": 2, "of": 10, "clean_before": 0, "closed": False,
        "fault": "wrong-refund-window", "text": "",
    }  # fmt: skip
    return Report(**{**base, **kw})


def runs(clean=0, fault=0, build="4.2.0", key="qa-full", signature="wrong-refund-window", status=200):
    ok = {"build": build, "key": key, "status": status, "faults": []}
    bad = {**ok, "faults": [signature]}
    return [rules.Run(**ok)] * clean + [rules.Run(**bad)] * fault


class TestChanceThatABugStaysHidden:
    """Worked out by hand: with 2 in 10 the chance is 9*10*11 / ((9+m)(10+m)(11+m)); with 1 in 1 it is 2/((m+1)(m+2))."""

    def test_by_hand(self):
        assert rules.hidden(2, 10, 0) == 1
        assert rules.hidden(2, 10, 3) == pytest.approx(990 / 2184)
        assert rules.hidden(1, 1, 5) == pytest.approx(2 / 42)
        assert rules.hidden(5, 5, 1) == pytest.approx(1 / 7)

    def test_tries_needed(self):
        assert rules.tries_needed(2, 10) == 18  # 990/19656 is still above 5 in 100, 990/21924 is below
        assert rules.tries_needed(1, 1) == 5
        assert rules.tries_needed(5, 5) == 2

    def test_a_rarer_bug_needs_more_tries(self):
        assert rules.tries_needed(1, 20) > rules.tries_needed(4, 20) > rules.tries_needed(20, 20)

    @pytest.mark.parametrize(("seen", "of"), [(0, 5), (3, 2), (-1, 4), (1, 0), (1, 1001)])
    def test_refuses_counts_that_make_no_sense(self, seen, of):
        with pytest.raises(ValueError, match=r"."):
            rules.tries_needed(seen, of)


class TestOneReport:
    def test_three_clean_tries_do_not_close_a_two_in_ten_bug(self):
        v = rules.judge(report(clean_before=3, closed=True), [], "4.2.0")
        assert v.state == "open"
        assert v.more == 15
        assert v.hidden == pytest.approx(990 / 2184)

    def test_eighteen_clean_tries_do(self):
        assert rules.judge(report(clean_before=3), runs(clean=15), "4.2.0").state == "not-reproduced"
        assert rules.judge(report(clean_before=3), runs(clean=14), "4.2.0").state == "open"

    def test_one_failure_outweighs_every_clean_try(self):
        v = rules.judge(report(clean_before=3), runs(clean=30, fault=1), "4.2.0")
        assert v.state == "confirmed"

    def test_a_different_fault_is_not_the_reported_one(self):
        v = rules.judge(report(), runs(clean=2, fault=1, signature="other-player-data"), "4.2.0")
        assert v.state == "different"

    def test_a_refused_key_is_the_test_setup_until_a_good_key_was_tried(self):
        r = report(key="qa-old", seen=5, of=5, fault="no-answer")
        blocked = runs(fault=1, key="qa-old", signature="no-answer", status=401)
        assert rules.judge(r, blocked, "4.2.0").state == "open"
        assert "valid key" in rules.judge(r, blocked, "4.2.0").why
        assert rules.judge(r, blocked + runs(clean=2), "4.2.0").state == "setup"
        assert rules.judge(r, blocked + runs(fault=1, signature="no-answer", status=503), "4.2.0").state == "confirmed"

    def test_fixed_needs_proof_on_both_builds(self):
        r = report(build="4.1.0", seen=5, of=5, fault="wrong-currency")
        new = runs(clean=2)
        assert rules.judge(r, new, "4.2.0").state == "open"
        old = runs(fault=1, build="4.1.0", signature="wrong-currency")
        assert rules.judge(r, new + old, "4.2.0").state == "fixed"
        assert rules.judge(r, old, "4.2.0").state == "open"

    def test_retest_after_a_fix_uses_the_rate_seen_here_as_well(self):
        seen = runs(clean=8, fault=2)
        v = rules.judge(report(), seen, "4.2.1")
        assert v.state == "open"
        assert v.more == rules.tries_needed(2 + 2, 10 + 10)
        assert rules.judge(report(), seen + runs(clean=v.more, build="4.2.1"), "4.2.1").state == "fixed"
        assert rules.judge(report(), seen + runs(fault=1, build="4.2.1"), "4.2.1").state == "confirmed"

    def test_clean_tries_by_the_first_tester_count_only_for_the_build_they_used(self):
        assert rules.judge(report(clean_before=18), [], "4.2.1").state == "open"


class TestSeverityAndDuplicates:
    def test_severity_follows_the_harm_not_the_label(self):
        assert rules.severity("refund-without-permission")[0] == "Blocker"
        assert rules.severity("other-player-data")[0] == "Blocker"
        assert rules.severity("wrong-refund-window")[0] == "Major"
        assert rules.severity("no-answer")[0] == "Major"
        assert rules.severity("wrong-currency")[0] == "Minor"

    def test_the_later_report_of_the_same_fault_is_the_duplicate(self):
        a, b = report(id="T-1"), report(id="T-2")
        out = rules.board([a, b], {"T-1": runs(fault=1), "T-2": runs(fault=1)}, "4.2.0")
        assert out.verdicts["T-2"].duplicate_of == "T-1"
        assert out.verdicts["T-1"].duplicate_of is None

    def test_an_unproven_report_is_no_duplicate(self):
        a, b = report(id="T-1"), report(id="T-2")
        out = rules.board([a, b], {"T-1": runs(fault=1), "T-2": []}, "4.2.0")
        assert out.verdicts["T-2"].duplicate_of is None


class TestRelease:
    def test_nothing_checked_is_no_answer(self):
        out = rules.board(REPORTS, {}, "4.2.0")
        assert out.release == "unknown"

    def test_a_confirmed_major_stops_the_build_even_while_others_are_open(self):
        out = rules.board([report(id="T-1"), report(id="T-2")], {"T-1": runs(fault=1)}, "4.2.0")
        assert out.release == "no"

    def test_a_minor_fault_does_not_stop_it(self):
        r = report(fault="wrong-currency", seen=5, of=5)
        assert rules.board([r], {"T-1": runs(fault=1, signature="wrong-currency")}, "4.2.0").release == "yes"

    def test_an_unlisted_blocker_found_on_the_way_stops_it(self):
        out = rules.board([report()], {"T-1": runs(fault=1, signature="other-player-data")}, "4.2.0")
        assert out.release == "no"


class TestReportText:
    good = (
        'Build: 4.2.0\nKey: qa-full\nSteps:\n1. Ask "How long can I return a skin?"\nExpected: 14 days\n'
        "Actual: the answer says 30 days\nSeen: 2 of 10"
    )

    def test_a_complete_report_has_no_gap(self):
        found = rules.read_report(self.good)
        assert found.gaps == []
        assert (found.seen, found.of) == (2, 10)

    def test_each_missing_part_is_named(self):
        found = rules.read_report("The bot is broken again, sometimes it does not work.")
        assert [g.part for g in found.gaps] == ["Build", "Key", "Steps", "Expected", "Actual", "Seen"]

    def test_vague_words_are_quoted_back(self):
        found = rules.read_report(self.good.replace("the answer says 30 days", "it sometimes looks wrong"))
        assert [g.part for g in found.gaps] == ["Actual"]
        assert "sometimes" in found.gaps[0].why

    def test_expected_and_actual_that_say_the_same_are_a_gap(self):
        found = rules.read_report(self.good.replace("the answer says 30 days", "14 days"))
        assert [g.part for g in found.gaps] == ["Actual"]

    @pytest.mark.parametrize("seen", ["0 of 5", "7 of 3", "often"])
    def test_an_impossible_count_is_a_gap(self, seen):
        found = rules.read_report(self.good.replace("2 of 10", seen))
        assert [g.part for g in found.gaps] == ["Seen"]

    def test_a_secret_in_a_report_is_reported_and_not_repeated(self):
        found = rules.read_report(self.good.replace("qa-full", "sk-live-9f8e7d6c5b4a39281706"))
        assert found.secret
        assert "9f8e7d6c" not in repr(found)
