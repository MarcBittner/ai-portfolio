"""Each expected number is worked out in the comment above it."""
from datetime import date, timedelta

import pytest

from refill import desk, load, pdc
from refill.load import Course, Fill
from refill.pdc import Rules

D = date
YEAR_END = D(2026, 12, 31)


def course(*fills, end=YEAR_END, stays=(), excluded=None):
    fs = [Fill(f"rx{i}", *f, False) if len(f) == 3 else Fill(f"rx{i}", *f) for i, f in enumerate(fills)]
    return Course("M", "statin", fs, end, list(stays), excluded)


A = "atorvastatin"


def test_early_refill_is_used_after_the_first_bottle():
    # 30 days from 1 Jan, refilled on 21 Jan: covered 1 Jan to 1 Mar, 60 days. Without the shift only 1 Jan to 19 Feb, 50.
    c = course((A, D(2026, 1, 1), 30), (A, D(2026, 1, 21), 30))
    assert pdc.count(c).covered.bit_count() == 60
    assert pdc.count(c, Rules(overlap=False)).covered.bit_count() == 50


def test_a_switch_to_another_drug_does_not_wait():
    # The old bottle is dropped on the day of the switch, so 21 Jan to 19 Feb is covered once: 50 days.
    c = course((A, D(2026, 1, 1), 30), ("rosuvastatin", D(2026, 1, 21), 30))
    assert pdc.count(c).covered.bit_count() == 50


def test_hospital_days_leave_the_count_and_the_pills_wait():
    # In hospital 11 to 20 Jan (discharged on the 21st): 10 days leave the count, the bottle lasts to 9 Feb.
    c = course((A, D(2026, 1, 1), 30), (A, D(2026, 6, 1), 30), stays=[(D(2026, 1, 11), D(2026, 1, 21))])
    k = pdc.count(c)
    assert k.counted.bit_count() == 365 - 10
    assert k.shifted[0][2] == k.bit(D(2026, 2, 9))


def test_reversed_fill_is_not_a_fill():
    c = course((A, D(2026, 1, 1), 30, False), (A, D(2026, 2, 1), 30, True))
    assert pdc.count(c).covered.bit_count() == 30
    assert pdc.count(c, Rules(reversal=False)).covered.bit_count() == 60


def test_last_safe_refill_day():
    # 365 days, 292 needed (80% of 365), so 73 may be missed.
    # 90 days from 1 Jan last to 31 Mar. 90 more from 20 Apr last to 18 Jul: 19 days missed.
    # From 19 Jul on nothing: 54 more may be missed, 19 Jul to 10 Sep. Medicine must be in hand on 11 Sep.
    c = course((A, D(2026, 1, 1), 90), (A, D(2026, 4, 20), 90))
    x = pdc.outlook(c, D(2026, 8, 1))
    assert (x.need, x.allowed, x.status) == (292, 73, "open")
    assert x.last_refill == D(2026, 9, 11)
    assert x.missed == 19 + 13
    assert x.runs_out == D(2026, 8, 1)
    assert pdc.outlook(c, D(2026, 9, 11)).status == "open"
    assert pdc.outlook(c, D(2026, 9, 12)).status == "lost"


def test_the_day_before_and_the_day_after_agree_with_the_projection():
    c = course((A, D(2026, 1, 1), 90), (A, D(2026, 4, 20), 90))
    p = pdc.projection(c, D(2026, 8, 1))
    i = (D(2026, 9, 11) - D(2026, 8, 1)).days
    assert p[i] == 80.0 and p[i + 1] < 80


def test_one_90_day_fill_can_be_enough_or_not():
    # 180 covered, 292 needed: 112 more. One 90-day fill cannot do it.
    c = course((A, D(2026, 1, 1), 90), (A, D(2026, 4, 20), 90))
    assert pdc.outlook(c, D(2026, 8, 1)).one_fill_90 is None
    # 210 covered: 82 more. A 90-day fill does it if at least 82 of its days fall in the year: by 11 Oct.
    c = course((A, D(2026, 1, 1), 90), (A, D(2026, 4, 1), 120))
    x = pdc.outlook(c, D(2026, 8, 1))
    assert x.one_fill_90 == x.last_refill == D(2026, 10, 11)


def test_secured_only_when_no_further_fill_is_needed():
    # 292 days in hand from 1 Jan.
    c = course((A, D(2026, 1, 1), 200), (A, D(2026, 3, 1), 92))
    assert pdc.outlook(c, D(2026, 5, 1)).status == "secured"
    c = course((A, D(2026, 1, 1), 200), (A, D(2026, 3, 1), 91))
    assert pdc.outlook(c, D(2026, 5, 1)).status == "open"


def test_who_is_not_in_the_measure():
    one = course((A, D(2026, 1, 1), 90))
    assert "Only one fill" in pdc.outlook(one, D(2026, 5, 1)).why
    short = course((A, D(2026, 11, 1), 30), (A, D(2026, 12, 1), 30))
    assert "61 days" in pdc.outlook(short, D(2026, 12, 5)).why
    ex = course((A, D(2026, 1, 1), 90), (A, D(2026, 4, 1), 90), excluded="insulin glargine")
    assert "insulin glargine" in pdc.outlook(ex, D(2026, 5, 1)).why


def test_leaving_the_plan_ends_the_period():
    # Enrolled to 30 Jun: 181 days, 145 needed.
    c = course((A, D(2026, 1, 1), 90), (A, D(2026, 4, 1), 60), end=D(2026, 6, 30))
    assert pdc.outlook(c, D(2026, 6, 1)).need == 145


@pytest.mark.parametrize(("off", "want"), [(["overlap"], "overlap"), (["hospital"], "hospital"), (["reversal"], "reversal")])
def test_a_client_number_is_traced_to_the_rule_that_makes_it(off, want):
    c = course((A, D(2026, 1, 1), 30), (A, D(2026, 1, 11), 30), (A, D(2026, 4, 1), 30, True), (A, D(2026, 5, 1), 30),
               stays=[(D(2026, 3, 10), D(2026, 3, 30))])
    t = D(2026, 6, 30)
    theirs = round(pdc.to_date(pdc.count(c, Rules().without(off)), t), 1)
    e = pdc.explain(c, t, theirs)
    assert (e["cause"], e["off"]) == ("rules", [want])


def test_a_missing_fill_and_an_unknown_number():
    c = course((A, D(2026, 1, 1), 30), (A, D(2026, 2, 5), 30), (A, D(2026, 3, 20), 30))
    t = D(2026, 4, 30)  # 120 days, 90 covered: 75%. Without the second fill 60 of 120: 50%.
    assert pdc.explain(c, t, 75)["cause"] == "same"
    e = pdc.explain(c, t, 50)
    assert e["cause"] == "fill"
    assert pdc.explain(c, t, 12)["cause"] == "unknown"


def files(claims, members="M1,\nM2,\n", stays=""):
    return ("member_id,rx_number,fill_date,drug,days_supply,type\n" + claims, "member_id,enrolled_to\n" + members, stays)


def test_claims_are_netted():
    cs, _ = load.load(*files("M1,7,2026-01-01,Atorvastatin,30,B1\nM1,7,2026-01-01,Atorvastatin,30,B2\n"
                             "M1,7,2026-01-01,Atorvastatin,90,B1\n"   # billed, taken back, billed again: one fill
                             "M1,8,2026-05-01,Atorvastatin,30,B1\nM1,8,2026-05-01,Atorvastatin,30,B1\n"  # sent twice
                             "M1,9,2026-07-01,Atorvastatin,30,B1\nM1,9,2026-07-01,Atorvastatin,30,B2\n"), 2026)
    fs = cs[0].fills
    assert [(f.day, f.reversed) for f in fs] == [(D(2026, 1, 1), False), (D(2026, 5, 1), False), (D(2026, 7, 1), True)]
    assert fs[0].supply == 90


def test_a_corrected_claim_uses_the_last_billed_supply():
    cs, _ = load.load(*files("M1,7,2026-01-01,metformin,90,B1\nM1,7,2026-01-01,metformin,90,B2\nM1,7,2026-01-01,metformin,30,B1\n"), 2026)
    assert cs[0].fills[0].supply == 30


@pytest.mark.parametrize(("claims", "say"), [
    ("M1,7,01/02/2026,metformin,30,B1\n", "line 2"),
    ("M1,7,2026-01-02,metformin,0,B1\n", "1 to 366"),
    ("M1,7,2026-01-02,metformin,30,P1\n", "B1 (billed) or B2"),
    ("M1,7,2025-01-02,metformin,30,B1\n", "no fill"),
])
def test_bad_lines_are_named(claims, say):
    with pytest.raises(load.InputError) as e:
        load.load(*files(claims), 2026)
    assert say in str(e.value)


def test_a_header_without_a_column_is_refused():
    with pytest.raises(load.InputError, match="Missing: type"):
        load.load("member_id,rx_number,fill_date,drug,days_supply\n", "member_id,enrolled_to\nM1,\n", "", 2026)


def two_weeks(claims, **more):
    c, m, s = files(claims, "".join(f"M{i},\n" for i in range(1, 6)))
    return desk.answer({"claims": c, "members": m, "stays": s, "client": "", "today": "2026-09-10", "per_day": 1, "lead": 1,
                        "goals": {}, **more})


def member(m, second, supply=90):
    return f"{m},a{m},2026-01-01,{A},90,B1\n{m},b{m},{second},{A},{supply},B1\n"


def test_the_member_with_the_nearest_deadline_is_called_first_and_lost_ones_are_not():
    # M1 and M2 both got 180 days, so 73 missed days take both to 11 Sep, whenever the gap was.
    # M3 got 29 days more: 10 Oct. M4 got 60 fewer: lost.
    group = member("M1", "2026-04-20") + member("M2", "2026-04-16") + member("M3", "2026-04-20", 119)
    a = two_weeks(group + member("M4", "2026-04-20", 30))
    assert [(c["member"], c["last_refill"]) for c in a["calls"]] == [
        ("M1", D(2026, 9, 11)), ("M2", D(2026, 9, 11)), ("M3", D(2026, 10, 10))]
    # One call a day, refill a day later: M1 today is in time, M2 tomorrow is not, so M3 gets that call.
    assert [c["call_on"] for c in a["calls"]] == [D(2026, 9, 10), None, D(2026, 9, 11)]
    assert a["totals"]["ours"]["reached"] == 2
    # The usual list starts with M4, who is lost, and is a day late for M1 and M2. M3 has 209 of 253 days,
    # 82.6%, so M3 is not on it at all.
    assert a["totals"]["usual"] == {"reached": 0, "calls": 3, "wasted": 3}
    assert two_weeks(group, per_day=2)["totals"]["ours"]["reached"] == 3


def test_a_far_chance_does_not_hide_that_the_near_one_is_too_late():
    # Statins for M1 end on 11 Sep. Blood pressure pills have until 11 Oct, over 30 days away. With 2 days to pick-up
    # a call on 10 Sep is too late for statins, so it must not be sold as the first call.
    ras = "M1,r1,2026-01-01,lisinopril,90,B1\nM1,r2,2026-04-01,lisinopril,120,B1\n"
    a = two_weeks(member("M1", "2026-04-20") + ras, lead=2)
    assert a["calls"][0]["last_refill"] == D(2026, 9, 11)
    assert a["calls"][0]["call_on"] is None
    assert a["totals"]["ours"] == {"reached": 0, "calls": 0, "wasted": 0}


def test_a_far_deadline_needs_no_call_yet():
    a = two_weeks(member("M3", "2026-04-20", 120))  # 11 Oct, 31 days ahead
    assert (a["calls"][0]["soon"], a["calls"][0]["call_on"]) == (False, None)


def test_no_calls_at_the_weekend():
    # 12 Sep 2026 is a Saturday.
    a = two_weeks(member("M3", "2026-04-20", 118), today="2026-09-12")
    assert a["calls"][0]["call_on"] == D(2026, 9, 14)


def test_a_goal_out_of_reach_is_said():
    a = two_weeks(member("M1", "2026-04-20") + member("M4", "2026-04-20", 30), goals={"statin": 80})
    m = a["measures"][0]
    assert (m["best"], m["reachable"], m["needed"]) == (50, False, 2)
    assert two_weeks(member("M1", "2026-04-20") + member("M4", "2026-04-20", 30), goals={"statin": 50})["measures"][0]["reachable"]


def test_runs_reads_bits():
    assert desk.runs(0b1100111) == [(0, 2), (5, 6)]


def test_brute_force_agrees_on_the_whole_sample():
    """The bit arithmetic against a plain day-by-day count of the last safe day."""
    q = desk.sample()
    today, courses, _ = desk.read(q)
    checked = 0
    for c in courses:
        x = pdc.outlook(c, today)
        if x.status not in ("open", "lost", "secured"):
            continue
        fills = sorted((f for f in c.fills if not f.reversed), key=lambda f: (f.day, f.rx))
        away = {a + timedelta(days=i) for a, b in c.stays for i in range((b - a).days)}
        have, free = set(), {}
        for f in fills:
            d, left = max(f.day, free.get(f.drug, f.day)), f.supply
            while left:
                if d not in away:
                    have.add(d)
                    left -= 1
                d += timedelta(days=1)
            free[f.drug] = d
        days = [fills[0].day + timedelta(days=i) for i in range((c.end - fills[0].day).days + 1)]
        days = [d for d in days if d not in away]
        good = [r for r in (today + timedelta(days=i) for i in range((c.end - today).days + 1))
                if 5 * sum(d in have or d >= r for d in days) >= 4 * len(days)]
        assert (x.last_refill if x.status == "open" else None) == (max(good) if x.status == "open" else None)
        assert bool(good) == (x.status != "lost")
        checked += 1
    assert checked > 60


def test_claims_after_today_are_not_known_yet():
    # Seen from 1 Aug, the fill of 1 Sep has not happened. 90 + 90 days in hand, not 270.
    claims = member("M1", "2026-04-01") + f"M1,c1,2026-09-01,{A},90,B1\n"
    a = two_weeks(claims, today="2026-08-01")
    assert a["calls"][0]["measures"][0]["worst"] == pytest.approx(100 * 180 / 365)
    assert any("after today" in n for n in a["notes"])


def test_a_reversed_insulin_claim_does_not_cancel_another_one():
    c = "M1,1,2026-01-01,metformin,90,B1\nM1,2,2026-05-01,insulin lispro,30,B1\n"
    back = "M1,3,2026-06-01,insulin lispro,30,B1\nM1,3,2026-06-01,insulin lispro,30,B2\n"
    assert load.load(*files(c + back), 2026)[0][0].excluded == "insulin lispro"
    assert load.load(*files("M1,1,2026-01-01,metformin,90,B1\n" + back), 2026)[0][0].excluded is None


def test_a_member_who_left_before_the_first_fill_gets_the_true_reason():
    cs, _ = load.load(*files("M1,7,2026-05-01,metformin,30,B1\n", members="M1,2026-03-31\n"), 2026)
    assert "left the plan" in pdc.outlook(cs[0], D(2026, 9, 1)).why


def test_line_numbers_survive_blank_lines_and_a_byte_order_mark():
    head = "\ufeff\nmember_id,rx_number,fill_date,drug,days_supply,type\n\n\n"
    with pytest.raises(load.InputError, match="line 5"):
        load.load(head + "M1,7,bad,metformin,30,B1\n", "member_id,enrolled_to\nM1,\n", "", 2026)


@pytest.mark.parametrize("claims", ["M1,7,2026-01-02,metformin,²,B1\n", f"M1,7,2026-01-02,metformin,{'9' * 5000},B1\n"])
def test_odd_digits_are_refused_not_crashed_on(claims):
    with pytest.raises(load.InputError, match="1 to 366"):
        load.load(*files(claims), 2026)


def test_an_unreadable_header_is_refused():
    with pytest.raises(load.InputError, match="not a readable CSV"):
        load.load('"' + "a" * 200_000, "member_id,enrolled_to\nM1,\n", "", 2026)


def test_several_missing_fills_that_fit_are_all_counted():
    # Three 30-day fills with gaps, 90 of 120 days. Without the second or without the third it is 60 of 120.
    # Without the first the period starts later.
    c = course((A, D(2026, 1, 1), 30), (A, D(2026, 2, 5), 30), (A, D(2026, 3, 20), 30))
    e = pdc.explain(c, D(2026, 4, 30), 50)
    assert (e["fill"].day, len(e["also"])) == (D(2026, 2, 5), 1)
