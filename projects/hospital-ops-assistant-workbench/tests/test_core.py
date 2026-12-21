from opsflow.data import SCENARIOS
from opsflow.engine import new_state, step
from opsflow.evaluate import ab, run_scenario, run_version
from opsflow.opportunities import rank


def talk(version, *say, **kw):
    st = new_state()
    for t in say:
        r = step(st, t, version, **kw)
        st = r["state"]
    return st


def test_happy_path_books_both_versions():
    for v in ("v1", "v2"):
        assert talk(v, "yes", "03/14/1962", "2", "yes")["outcome"] == "booked"


def test_v1_misses_casual_wording_v2_gets_it():
    say = ("yeah that's me", "March 14 1962", "the tuesday one", "sure")
    assert talk("v1", *say)["outcome"] == "handoff_fallback"
    assert talk("v2", *say)["outcome"] == "booked"


def test_urgent_symptom_escalates_before_anything_else():
    assert talk("v1", "yes", "03/14/1962", "I have chest pain")["outcome"] == "escalated_clinical"


def test_identity_fails_after_two_wrong_dates():
    assert talk("v2", "yes", "01/01/1990", "02/02/1990")["outcome"] == "handoff_identity"


def test_system_down_hands_off_and_reports_the_failed_tool():
    st = new_state(system_down=True)
    for t in ("yes", "03/14/1962", "1"):
        st = step(st, t)["state"]
    r = step(st, "yes")
    assert r["state"]["outcome"] == "handoff_system" and r["tools"][0] == {"tool": "ehr.book", "ok": False, "detail": "503 from scheduling API"}


def test_ended_conversation_stays_ended():
    st = talk("v2", "no")
    assert step(st, "yes")["reply"] == "This conversation has ended." and st["turns"] == 1


def test_v2_passes_every_scenario_and_v1_does_not():
    assert run_version("v2")["pass_rate"] == 1.0
    assert run_version("v1")["pass_rate"] < 0.8


def test_ab_no_regressions_and_fixes_listed():
    r = ab()
    assert r["regressions"] == [] and {"s02", "s07", "s09"} <= set(r["fixed"])


def test_breakdowns_name_the_node_and_text():
    b = run_version("v1")["breakdowns"]
    assert {"node": "offer", "text": "will my insurance cover this?", "scenario": "s07"} in b


def test_every_scenario_ends():
    for sc in SCENARIOS:
        assert run_scenario(sc, "v2")["outcome"] != "unfinished"


def test_model_label_used_only_when_allowed(fake_model):
    fake_model["reply"] = "afternoon"
    st = talk("v2", "yes", "03/14/1962", "none")
    r = step(st, "after lunch works", "v2", use_model=True)
    assert r["intent"] == "afternoon" and r["model"]["answered"]
    fake_model["reply"] = "rm -rf"
    r = step(st, "after lunch works", "v2", use_model=True)
    assert r["intent"] == "unknown"


def test_model_not_used_on_v1(fake_model):
    fake_model["reply"] = "yes"
    assert step(new_state(), "affirmative", "v1", use_model=True)["intent"] == "unknown"


def test_ranking_needs_systems_and_orders_by_hours():
    full = rank(["ehr_scheduling", "sms", "crm", "voice", "payer_portal"])
    assert all(r["ready"] for r in full) and [r["score"] for r in full] == sorted((r["score"] for r in full), reverse=True)
    part = rank(["sms"])
    assert not any(r["ready"] for r in part) and part[0]["missing"]
    assert next(r for r in rank(["voice", "ehr_scheduling", "sms"]) if r["id"] == "discharge_followup")["ready"]
