"""Consequences and advice, on small logs with answers worked out by hand."""
from datetime import date

from test_records import DONOR, FULL, LIVE, A, B, C, D, ev

from identityrollout.records import Rule
from identityrollout.review import Partner, Plan, add_working_days, review

DAY = date(2027, 1, 11)  # a Monday


def plan(partners, rule=FULL, release=date(2027, 1, 19), hours=8.0):
    return Plan(rule=rule, partners=partners, today=DAY, release=release, hours=hours)


def told(name, **kw):
    return Partner(name, **{"notice_days": 5, "told_on": date(2027, 1, 4), **kw})


def test_working_days_skip_the_weekend():
    assert add_working_days(DAY, 5) == date(2027, 1, 18)
    assert add_working_days(date(2027, 1, 15), 1) == date(2027, 1, 18)
    assert add_working_days(date(2027, 1, 16), 0) == date(2027, 1, 18)


TWICE = [
    ev(1, "intake", A, partner="P"),
    ev(2, "repair", B, old=A, partner="P"),
    ev(3, "credit", A, "label", partner="P", amount=120),
    ev(4, "credit", B, partner="P", amount=150),
]


def test_second_credit_for_one_phone_is_found():
    got = review(TWICE, plan([told("P")]))
    g = got["groups"][0]
    assert [c["event"] for c in g["paid_twice"]] == ["4"]
    assert g["paid_twice"][0]["amount"] == 150
    assert g["verdict"] == "go"
    assert g["minutes"] == 45


def test_refused_credit_is_owed_when_the_other_credit_was_the_donor():
    log = DONOR[:5] + [ev(7, "refused", A, amount=110)]
    g = review(log, plan([told("P")]))["groups"][0]
    assert [c["event"] for c in g["owed"]] == ["7"]
    assert g["paid_twice"] == []


CERT = [
    ev(1, "test", A, partner="P", result="pass"),
    ev(2, "repair", B, old=A, partner="P"),
    ev(3, "intake", C, partner="P"),
    ev(4, "repair", A, old=C, partner="P"),
    ev(5, "test", A, partner="P", result="pass"),  # reads board A, now in C's housing
    ev(6, "certificate", A, "label", partner="P"),  # sticker A: the first housing, now with board B, untested
]


def test_certificate_backed_by_another_phones_test_is_withdrawn():
    g = review(CERT, plan([told("P")]))["groups"][0]
    assert [c["event"] for c in g["withdraw"]] == ["6"]


def test_certificate_gains_its_proof_when_the_split_is_healed():
    log = [ev(1, "intake", A), ev(2, "repair", B, old=A), ev(3, "test", B, result="pass"),
           ev(4, "certificate", A, "label")]
    g = review(log, plan([told("P")]))["groups"][0]
    assert g["withdraw"] == [] and [c["event"] for c in g["gained"]] == ["4"]


def test_test_older_than_thirty_days_or_failed_is_no_proof():
    from identityrollout.review import proven_ids
    old = [ev(1, "test", A, result="pass"), ev(2, "certificate", A)]
    assert proven_ids(old) == {"2"}
    late = old[1].__class__("2", "2026-12-02T09:00", "P", "certificate", A, "electronic", None, "", 0.0)
    assert not proven_ids([old[0], late])
    fail = ev(1, "test", A, result="fail")
    assert not proven_ids([fail, old[1]])


SHARED = [
    ev(1, "intake", A, partner="Insurer"),
    ev(2, "repair", B, old=A, partner="Shop"),
    ev(3, "test", B, partner="Shop", result="pass"),
    ev(4, "intake", C, partner="Quiet"),
]


def test_partners_that_share_a_changed_phone_can_only_go_together():
    got = review(SHARED, plan([told("Shop"), Partner("Insurer", notice_days=10), told("Quiet")]))
    tied = got["groups"][0]
    assert tied["partners"] == ["Insurer", "Shop"]
    # only the shop's own number changes, so the insurer needs no notice of its own
    assert tied["verdict"] == "go"
    assert got["unchanged"] == ["Quiet"]


def test_group_waits_for_the_slowest_notice():
    log = SHARED + [ev(5, "intake", B, partner="Insurer")]
    got = review(log, plan([told("Shop"), Partner("Insurer", notice_days=10), told("Quiet")]))
    g = got["groups"][0]
    assert g["verdict"] == "hold"
    assert g["earliest"] == "2027-01-25"
    assert "Insurer" in g["reasons"][0]
    later = review(log, plan([told("Shop"), Partner("Insurer", notice_days=10), told("Quiet")],
                             release=date(2027, 1, 25)))
    assert later["groups"][0]["verdict"] == "hold"  # nobody has told them yet
    sent = review(log, plan([told("Shop"), Partner("Insurer", notice_days=10, told_on=DAY), told("Quiet")],
                            release=date(2027, 1, 25)))
    assert sent["groups"][0]["verdict"] == "go"


def test_certificates_wait_for_the_partners_yes():
    ask = told("P", ask_before_withdrawal=True)
    assert review(CERT, plan([ask]))["groups"][0]["verdict"] == "hold"
    yes = told("P", ask_before_withdrawal=True, agreed=True)
    assert review(CERT, plan([yes]))["groups"][0]["verdict"] == "go"


def two_groups():
    cheap = [ev(1, "intake", A, partner="Low"), ev(2, "repair", B, old=A, partner="Low"),
             ev(3, "credit", A, "label", partner="Low", amount=50), ev(4, "credit", B, partner="Low", amount=50)]
    dear = [ev(11, "intake", C, partner="High"), ev(12, "repair", D, old=C, partner="High"),
            ev(13, "credit", C, "label", partner="High", amount=50),
            ev(14, "credit", D, partner="High", amount=400)]
    return cheap + dear, [told("Low"), told("High")]


def test_short_hours_go_to_the_group_that_loses_most_by_waiting():
    log, partners = two_groups()
    got = review(log, plan(partners, hours=1.0))
    verdicts = {g["partners"][0]: g["verdict"] for g in got["groups"]}
    assert verdicts == {"High": "go", "Low": "hours"}
    more = review(log, plan(partners, hours=1.5))
    assert {g["verdict"] for g in more["groups"]} == {"go"}


def test_rule_that_adds_contradictions_is_stopped():
    log = [ev(1, "credit", A, amount=80), ev(2, "repair", B, old=A), ev(3, "refused", A, "label", amount=80)]
    got = review(log, plan([told("P")], rule=Rule(True, False, False)))
    g = got["groups"][0]
    assert g["verdict"] == "worse"
    assert got["variants"][0]["contradictions"] == 0


def test_live_rule_changes_nothing():
    got = review(SHARED, plan([told("Shop"), told("Insurer"), told("Quiet")], rule=LIVE))
    assert got["groups"] == [] and len(got["unchanged"]) == 3


def test_half_a_rule_that_moves_the_split_elsewhere_is_stopped_even_if_the_count_stays_equal():
    log = TWICE[:2] + [ev(3, "test", B), ev(4, "intake", A, "label")]
    g = review(log, plan([told("P")], rule=Rule(True, False, False)))["groups"][0]
    assert g["contradictions_live"] == g["contradictions_new"] == 1
    assert g["verdict"] == "worse"
    assert review(log, plan([told("P")]))["groups"][0]["verdict"] == "go"


def test_rule_is_not_blamed_for_a_dismantled_phone_that_really_came_back():
    log = TWICE[:2] + [ev(3, "scrap", B), ev(4, "intake", A, "label")]
    g = review(log, plan([told("P")]))["groups"][0]
    assert g["contradictions_new"] > 0
    assert g["verdict"] == "go"


def test_hours_in_the_reason_match_the_hours_in_the_table():
    got = review(TWICE, plan([told("P")], hours=0.5))
    assert got["groups"][0]["minutes"] == 45
    assert got["groups"][0]["reasons"] == ["Its corrections take 0.75 h. The team has 0.5 h."]


def test_length_of_the_log_is_given_in_days():
    assert review(TWICE, plan([told("P")]))["days"] == 3


def test_proof_check_reads_a_long_record_once():
    class Counted(list):
        passes = 0

        def __iter__(self):
            Counted.passes += 1
            return super().__iter__()

    from identityrollout.review import proven_ids
    log = Counted([ev(1, "test", A, result="pass"), ev(2, "certificate", A), ev(3, "repair", B, old=A),
                   ev(4, "certificate", B), ev(5, "test", B, result="pass"), ev(6, "certificate", B)])
    assert proven_ids(log) == {"2", "6"}
    assert Counted.passes == 1
