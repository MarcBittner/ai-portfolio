"""The sample week and the rules around the plan, checked against numbers worked out by hand."""
from datetime import date, timedelta

import pytest
from helpers import MONDAY, system, workspace

from oneit import advice, inventory, sample, usage
from oneit.model import PlanError, apply_patch
from oneit.plan import make_plan
from oneit.survivors import choose


@pytest.fixture
def ws():
    return sample.workspace(MONDAY)


def urgent(ws):
    return [d for d in advice.decisions(ws, make_plan(ws)) if d.urgent]


def best(out):
    return next(w for w in out["ways"] if w["best"])


# Which one survives

def test_the_cheaper_one_over_three_years_survives():
    # A: 10 seats at 1,000 for 20 people = 2,000 a year, 6,000 over three, plus 40 h x 70 = 2,800 to move B's people.
    # B: 10 seats at 3,000 = 6,000 a year, 18,000 over three, plus the same move. Contracts end today: nothing left.
    ws = workspace(system("a", "A", "Chat", annual_cost=1_000, contract_end=MONDAY),
                   system("b", "B", "Chat", annual_cost=3_000, contract_end=MONDAY), keepers=False)
    c = choose(ws)["chat"]
    assert c.survivor == "a" and [x.total for x in c.candidates] == [8_800, 20_800]
    assert "$12,000 cheaper" in c.reason


def test_what_is_left_on_the_other_contract_can_turn_the_choice():
    # Keeping A still owes B two years of 3,000. Keeping B still owes A nothing.
    # A: 2,400 x 2 x 3 = 14,400 + 2,800 + 6,000 = 23,200. B: 3,000 x 2 x 3 = 18,000 + 2,800 = 20,800.
    ws = workspace(system("a", "A", "Chat", annual_cost=2_400, contract_end=MONDAY),
                   system("b", "B", "Chat", annual_cost=3_000, contract_end=MONDAY + timedelta(730)), keepers=False)
    c = choose(ws)["chat"]
    assert [x.total for x in c.candidates] == [23_200, 20_800] and c.survivor == "b"


def test_near_equal_cost_moves_fewer_people():
    ws = workspace(system("a", "A", "Chat", seats=10, contract_end=MONDAY),
                   system("b", "B", "Chat", seats=90, annual_cost=110_000, contract_end=MONDAY), keepers=False,
                   headcount=100)
    c = choose(ws)["chat"]
    a, b = c.candidates
    assert (a.run_cost, b.run_cost) == (360_000, 366_666) and c.survivor == "b"


def test_a_cheap_tool_without_a_baa_does_not_survive():
    ws = workspace(system("a", "A", "Chat", annual_cost=1, patient_data=True, baa=False),
                   system("b", "B", "Chat", annual_cost=90_000), keepers=False)
    c = choose(ws)["chat"]
    assert c.survivor == "b" and "without a signed BAA" in c.reason
    signed = apply_patch(ws, {"systems": {"a": {"baa": True}}})
    assert choose(signed)["chat"].survivor == "a"


# The sample week

@pytest.mark.parametrize("weeks", range(0, 104, 5))
def test_the_sample_tells_the_same_story_every_week(weeks):
    ws = sample.workspace(MONDAY + timedelta(weeks=weeks))
    assert [(d.kind, d.system) for d in urgent(ws)] == [
        ("baa", "harbor-chat"), ("trap", "directory"), ("unlisted", "")]
    assert urgent(ws)[1].money == 46_800 and urgent(ws)[1].due == ws.as_of + timedelta(4)
    way = best(advice.ways_out(ws, "directory"))
    assert way["title"] == "Repoint Harbor laptop management now" and way["money_change"] == -46_800
    ws = apply_patch(apply_patch(ws, way["patch"]), {"systems": {"directory": {"notice": "sent"}}})
    ws = apply_patch(ws, {"set": {"lost_weeks": [ws.as_of, ws.as_of + timedelta(7)]}})
    assert [d.title for d in urgent(ws) if d.kind == "gap"] == [
        "14 sites would be without Cedar desk phones for 5 days",
        "12 sites would be without Harbor on-site directory for 6 days"]
    way = best(advice.ways_out(ws, "cedar-phones"))
    assert way["key"] == "contractor" and way["money_change"] == 3_800 and way["clinic_days"] == 0
    assert make_plan(apply_patch(ws, way["patch"])).clinic_days == 0


def test_the_sample_directory_by_hand(ws):
    """40 h a week. Phones first: 40 h + 117 people x 0.5 h = 98.5 h.

    Directory: 36 h + 104 x 0.5 h + 24 h to repoint the health record that stays = 112 h. With both others repointed
    (10 h and 12 h) and 1 h for the fax people: 233.5 h, which ends on Friday of week six, plus 7 days.
    """
    both = {"systems": {"harbor-devices": {"repoint_early": True}, "harbor-vpn": {"repoint_early": True}}}
    p = make_plan(apply_patch(ws, both | {"set": {"protect": ["directory"]}}))
    assert p.items["cedar-phones"].hours == 98.5 and p.items["directory"].hours == 134
    p = make_plan(apply_patch(ws, {"systems": {
        **both["systems"], "directory": {"notice": "sent", "contract_end": MONDAY + timedelta(49)}}}))
    assert p.items["directory"].work_done == date(2026, 2, 13)
    assert p.items["directory"].off == date(2026, 2, 20)


def test_with_half_the_hours_a_sent_notice_leaves_sites_without_the_directory(ws):
    ws = apply_patch(ws, {"systems": {"directory": {"notice": "sent"}}, "set": {"team_hours": 20}})
    assert any(d.kind == "gap" and d.system == "directory" for d in urgent(ws))


def test_ways_out_say_what_they_do_to_others():
    # 40 h each and both contracts end on Friday: saving fax lets phones renew.
    ws = workspace(system("fax", annual_cost=2_400, contract_end=date(2026, 1, 9)),
                   system("phones", contract_end=date(2026, 1, 9)))
    out = advice.ways_out(ws, "fax")
    first = next(w for w in out["ways"] if w["key"] == "first")
    assert first["money_change"] == 9_600
    assert first["side_effects"] == ["Phones would cost $12,000 more after its contract ends"]
    # A month at 200 plus 25% is 250. A contractor for a week of 20 h is not enough; 40 h is, at 3,800.
    assert next(w for w in out["ways"] if w["key"] == "bridge")["money_change"] == 250 - 2_400
    hire = next(w for w in out["ways"] if w["key"] == "contractor")
    assert hire["patch"]["set"]["contractor_hours"] == 40 and hire["money_change"] == 3_800 - 2_400
    assert best(out)["key"] == "bridge"


def test_an_extension_names_the_months_that_are_paid():
    # Two months would be enough for the plan as it stands. With an extension agreed another order is better, and the
    # directory is off within one started month: 46,800 / 12 x 1.25 = 4,875 instead of a renewal for 46,800.
    ws = sample.workspace(date(2026, 12, 21))
    bridge = next(w for w in advice.ways_out(ws, "directory")["ways"] if w["key"] == "bridge")
    assert bridge["money_change"] == 4_875 - 46_800 and bridge["title"] == "Pay month to month for 1 month"
    assert make_plan(apply_patch(ws, bridge["patch"])).items["directory"].money == 4_875


def test_no_way_out_is_needed_when_the_plan_is_fine(ws):
    with pytest.raises(PlanError, match="nothing to get out of"):
        advice.ways_out(ws, "harbor-guard")


def test_waiting_days_cannot_be_bought_with_hours():
    ws = workspace(system("phones", wait_days=28, contract_end=date(2026, 1, 20)))
    out = advice.ways_out(ws, "phones")
    assert any("waiting days" in n["reason"] for n in out["unavailable"])
    assert "contractor" not in [w["key"] for w in out["ways"]]


# The switch-off

def test_the_fax_server_cannot_go_off_and_then_it_can(ws):
    refused = advice.switch_off(ws, "harbor-fax")
    assert not refused["allowed"]
    assert refused["reasons"] == [
        "2 people signed in within the last 14 days, most recently at Pinecrest, 3 times before 8 a.m.",
        "412 records missing from the archive: 17,848 of 18,260."]
    clean = "\n".join(line for line in sample.sign_in_csv(ws).splitlines() if "fax server" not in line)
    ws.sign_ins, _ = usage.read(ws, clean)
    ws = apply_patch(ws, {"systems": {"harbor-fax": {"records_archived": 18_260}}})
    assert advice.switch_off(ws, "harbor-fax")["reasons"] == [
        "No sign-in export covers it. That is not proof that nobody uses it."]
    ws.sign_ins, _ = usage.read(ws, clean + "\nHarbor fax server,ha-015,Pinecrest,2025-12-10T06:50")
    done = advice.switch_off(ws, "harbor-fax")
    assert done["allowed"]
    off = apply_patch(ws, done["patch"])
    assert any(d.kind == "unused" and d.system == "harbor-fax" for d in urgent(off))


def test_a_system_others_need_cannot_be_switched_off(ws):
    ws = apply_patch(ws, {"systems": {"directory": {"status": "moved"}}})
    assert any("Harbor laptop management and Harbor clinic VPN" in r
               for r in advice.switch_off(ws, "directory")["reasons"])


def test_a_tool_that_stays_and_a_planned_repoint_still_count_as_needing_it(ws):
    ws = apply_patch(ws, {"systems": {"directory": {"status": "moved"}, "harbor-devices": {"repoint_early": True}}})
    refused = advice.switch_off(ws, "directory")["reasons"][0]
    assert refused.startswith("Harbor health record, Harbor laptop management and Harbor clinic VPN still need it")
    done = {i: {"needs": []} for i in ("harbor-ehr", "harbor-devices", "harbor-vpn")}
    assert not any("need it" in r for r in advice.switch_off(apply_patch(ws, {"systems": done}), "directory")["reasons"])


def test_the_hours_are_shown_with_their_parts(ws):
    # 36 + 104 x 0.5 + 24 = 112
    assert advice.overview(ws)["items"]["directory"]["work"] == [
        "36 h to move off it", "52 h for 104 people at 30 minutes each", "24 h to repoint Harbor health record"]


def test_a_missed_notice_is_a_renewal_that_is_still_to_come(ws):
    late = next(d for d in advice.decisions(ws, make_plan(ws)) if d.kind == "locked")
    assert late.system == "harbor-chat" and "will renew for $6,500" in late.why


def test_the_money_on_the_first_screen_by_hand(ws):
    # Survivors for everyone, 236 people: 18,400 x 236/128 = 33,925; both health records 380,000; phones 32,400 x
    # 236/108 = 70,800; mail 30,700 x 236/128 = 56,603; laptops 22,678; app access 15,400 x 202/128 = 24,303;
    # help desk 27,288; fax 7,200 x 74/40 = 13,320; protection 21,500 x 236/140 = 36,243; chat 16,900 x 189/128 = 24,954.
    s = advice.overview(ws)["summary"]
    assert s["yearly_before"] == 791_500 and s["per_person_before"] == 3_354
    assert s["yearly_after"] == 690_114 and s["per_person_after"] == 2_924
    # Directory renewal 46,800 and the text app whose notice date has passed, 6,500.
    assert s["waste"] == 53_300


@pytest.mark.parametrize("today, monday", [
    (date(2026, 1, 5), date(2026, 1, 5)), (date(2026, 1, 9), date(2026, 1, 5)), (date(2026, 1, 10), date(2026, 1, 12)),
    (date(2026, 1, 11), date(2026, 1, 12))])
def test_a_weekend_visitor_gets_the_week_ahead(today, monday):
    # The sample letter is due on a Friday: on a Saturday it would already be too late.
    assert sample.week_for(today) == monday


def test_an_old_export_proves_nothing(ws):
    later = apply_patch(ws, {"set": {"as_of": MONDAY + timedelta(8)}})
    assert any("Load a current one" in r for r in advice.switch_off(later, "harbor-fax")["reasons"])


# Reading files

def test_sign_ins_count_people_not_lines(ws):
    text = """system;person;clinic;signed_in_at
Harbor fax server;ha-1;Pinecrest;2026-01-02T06:50
harbor FAX server;HA-1;Pinecrest;2026-01-02T09:00Z
Harbor fax server;ha-2;Upland;2025-12-08 13:00
Harbor fax server;ha-3;Upland;2025-11-01 13:00
Mystery app;ha-9;Upland;2026-01-02T10:00
Harbor fax server;ha-4;Upland;yesterday
Harbor fax server;;Upland;2026-01-02T10:00
Harbor fax server;ha-5;Upland;2026-02-02T10:00"""
    found, problems = usage.read(ws, text)
    fax = found.systems["harbor-fax"]
    assert (fax.people, fax.recent_people, fax.recent_early) == (2, 1, 1)
    assert fax.clinics == {"Pinecrest": 1, "Upland": 1}
    assert [u.name for u in found.unlisted] == ["Mystery app"]
    assert [p.split(":")[0] for p in problems] == ["Line 7", "Line 8", "Line 9"]


def test_the_tool_list_survives_a_round_trip(ws):
    again = inventory.read(ws, inventory.write(ws))
    plain = apply_patch(ws, {"set": {"sign_ins": None}})
    early = apply_patch(ws, {"systems": {"harbor-vpn": {"repoint_early": True}}})
    assert inventory.read(ws, inventory.write(early)).system("harbor-vpn").repoint_early
    chosen = apply_patch(ws, {"set": {"decisions": {"Phones": "cedar-phones"}}})
    assert inventory.read(ws=chosen, text=inventory.write(chosen)).decisions == {"Phones": "cedar-phones"}
    assert make_plan(again).money == make_plan(plain).money
    assert len(again.systems) == len(ws.systems) and again.decisions == ws.decisions


def test_a_bad_tool_list_names_the_lines(ws):
    text = inventory.write(ws).splitlines()
    head = text[0]
    row = "Pager,Cedar,Paging,\"$1,200\",3/31/2026,30,5,no,maybe,no,ten"
    with pytest.raises(PlanError) as e:
        inventory.read(ws, f"{head}\n{row}")
    assert "Line 2: patient_data must be yes or no" in str(e.value) and "move_hours must be a number" in str(e.value)
    good = inventory.read(ws, f"{head}\n" + row.replace("maybe", "no").replace("ten", "10"))
    assert good.systems[0].annual_cost == 1_200 and good.systems[0].contract_end == date(2026, 3, 31)
    with pytest.raises(PlanError, match="Missing: side"):
        inventory.read(ws, "name,function\nx,y")
