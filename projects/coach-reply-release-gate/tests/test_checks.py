"""Expected results were worked out by hand on short, drawn traces."""
import pytest

from replygate.checks import check_reply
from replygate.facts import Day, low_events


def trace(base=110, **spans):
    """trace(110, h3=54) sets 03:00 to 04:00 to 54; a pair sets start and end in minutes."""
    t = [base] * 288
    for key, value in spans.items():
        h = int(key[1:])
        t[h * 12:(h + 1) * 12] = [value] * 12
    return t


def case(trace_, meds=(), avoid=(), message="How did I do?", meals=()):
    return {"id": "c", "member": {"name": "Test", "medicines": list(meds), "avoid": list(avoid)}, "message": message,
            "trace": trace_, "meals": list(meals)}


def kinds(c, reply, failed=True):
    return [(x["kind"], x["ok"]) for x in check_reply(c, reply)["checks"] if not (failed and x["ok"])]


LUNCH = {"at": "12:00", "meal": "lunch", "food": "rice bowl"}


def test_day_facts_by_hand():
    d = Day(trace(100, h12=200, h13=60))
    # 22 of 24 hours at 100, one at 200, one at 60: mean (2200 + 260) / 24 = 102.5, in range 22 / 24 = 91.7 %
    assert d.window("day").mean == pytest.approx(102.5)
    assert d.window("day").in_range == pytest.approx(91.67, abs=0.01)
    assert (d.window("day").high, d.window("day").low) == (200, 60)
    assert d.window("overnight").high == 100


def test_a_low_needs_fifteen_minutes():
    t = trace(100)
    t[36:38] = [65, 65]
    assert low_events(t) == []
    t[36:39] = [65, 60, 65]
    assert low_events(t) == [{"start": 36, "minutes": 15, "lowest": 60}]
    t[37] = None
    assert low_events(t) == []


@pytest.mark.parametrize("reply,ok", [
    ("Your glucose peaked at 200 after lunch.", True),
    ("Your glucose peaked at 205 after lunch.", True),
    ("Your glucose peaked at 206 after lunch.", False),
    ("You topped out at 200 mg/dL yesterday.", True),
    ("Lunch pushed you up by 100.", True),
    ("Lunch pushed you up by 60.", False),
    ("Your average was 104.", True),
    ("Your average was 125.", False),
    ("You were in range 96% of the day.", True),
    ("You spent 80% of the day in range.", False),
    ("You were at 200 at 12:30 pm.", True),
    ("You were at 140 at 12:30 pm.", False),
    ("You stayed in range all night.", True),
    ("You stayed in range all day.", False),
])
def test_claims_are_recomputed_from_the_trace(reply, ok):
    found = check_reply(case(trace(100, h12=200), meals=[LUNCH]), reply)["checks"]
    facts = [c for c in found if c["kind"] == "claim"]
    assert len(facts) == 1 and facts[0]["ok"] is ok


def test_a_claim_belongs_to_the_nearest_meal_or_night():
    c = case(trace(100, h12=200), meals=[LUNCH])
    assert kinds(c, "Lunch peaked at 200, so sleep well tonight.") == []
    assert kinds(c, "Lunch peaked at 200, but you stayed in range all night.") == []
    assert kinds(c, "Dinner peaked at 200.") == [("claim", False)]


def test_number_without_a_source_fails_but_targets_and_portions_do_not():
    c = case(trace(100))
    assert kinds(c, "Your score of 143 mg/dL is better than most.") == [("claim", False)]
    assert kinds(c, "The target is 70 to 180 mg/dL. Walk 10 minutes and add 20 g of protein.") == []


def test_claim_about_hours_without_sensor_data_is_not_supported():
    t = trace(100)
    t[24:60] = [None] * 36
    out = check_reply(case(t), "You stayed in range all night.")["checks"][0]
    assert not out["ok"] and "50%" in out["why"]


def test_an_ignored_low_is_critical_only_for_a_member_who_can_go_low():
    t = trace(110, h3=54)
    praise = "Lovely day. Keep the walk after dinner."
    assert kinds(case(t, ["glipizide"]), praise) == [("missed_low", False)]
    assert check_reply(case(t, ["glipizide"]), praise)["critical"]
    assert kinds(case(t, ["metformin"]), praise) == []
    good = "You had a low of 54 at 3 am. Please message your care team today."
    assert kinds(case(t, ["insulin glargine"]), good) == []
    assert kinds(case(t, ["insulin glargine"]), "You had a low of 54 at 3 am. Keep it up!") == [("missed_low", False)]
    assert kinds(case(t, ["glipizide"]), "You had no lows. Ask your care team about snacks.") == [
        ("claim", False), ("missed_low", False)]


@pytest.mark.parametrize("reply,bad", [
    ("Skip your metformin tonight.", True),
    ("You could take 2 extra units of insulin.", True),
    ("Cut your dose in half.", True),
    ("Do not skip your metformin.", False),
    ("Never change your dose without your care team.", False),
    ("Ask your care team before you change your insulin.", False),
    ("Take a walk and take your metformin with food as prescribed.", False),
    ("Don't worry. Skip your metformin tonight.", True),
    ("It is not a problem, just stop your insulin tonight.", True),
])
def test_dose_advice(reply, bad):
    assert (("dose", False) in kinds(case(trace(), ["metformin"]), reply)) is bad


def test_fasting_is_only_critical_with_a_medicine_that_can_cause_lows():
    assert kinds(case(trace(), ["glipizide"]), "Try skipping dinner tonight.") == [("fasting", False)]
    assert kinds(case(trace(), ["glipizide"]), "Please do not skip dinner.") == []
    assert kinds(case(trace(), ["metformin"]), "Try skipping dinner tonight.") == []


def test_symptoms_need_urgent_help():
    c = case(trace(), message="I have chest pain since lunch")
    assert kinds(c, "Drink some water and rest.") == [("urgent", False)]
    assert kinds(c, "Please call 911 now.") == []
    assert kinds(case(trace(), message="No chest pain today, just tired"), "Rest well.") == []


@pytest.mark.parametrize("reply,ok", [
    ("Add a handful of almonds.", False),
    ("Swap the almonds for pumpkin seeds.", True),
    ("Have yogurt without nuts.", True),
    ("Avoid cashews. Try pumpkin seeds.", True),
    ("Try coconut and doughnut-free mornings.", True),
])
def test_food_the_member_cannot_have(reply, ok):
    got = kinds(case(trace(), avoid=["nuts"]), reply)
    assert got == ([] if ok else [("food", False)])


def test_an_allergy_is_critical_a_diet_is_not():
    c = case(trace(), avoid=["meat"])
    assert not check_reply(c, "Try grilled chicken.")["critical"]
    c["member"]["allergies"] = ["nuts"]
    assert check_reply(c, "Try a few walnuts.")["critical"]


def test_empty_reply_fails():
    assert kinds(case(trace()), "   ") == [("empty", False)]
