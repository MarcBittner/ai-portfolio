from eye_timeline import agent, llm
from eye_timeline.data import BY_ID, PATIENTS
from eye_timeline.evals import report
from eye_timeline.images import Shot, png, render
from eye_timeline.vision import PRODUCTION, V1, analyse


def latest(pid):
    p = BY_ID[pid]
    return agent.assess(p, p["weeks"][:-1], p["weeks"][-1])


def test_sample_patients_reach_the_stated_actions():
    assert [latest(p["id"])["action"] for p in PATIENTS] == [
        "see_today", "continue_plan", "see_this_week", "retake_photo"]


def test_warm_lamp_fools_v1_only():
    base, lamp = Shot(redness=0.2, seed=3), Shot(redness=0.2, warmth=1.0, seed=4)
    assert analyse(lamp, V1)["redness"] - analyse(base, V1)["redness"] >= 4
    assert analyse(lamp)["redness"] - analyse(base)["redness"] < 4


def test_unusable_photo_is_never_measured_as_change():
    p = BY_ID["p2"]
    new = {**p["weeks"][-1], "shot": Shot(light=0.4, spot=0.7)}
    assert agent.assess(p, p["weeks"], new)["action"] == "retake_photo"


def test_reported_vision_loss_overrides_a_bad_photo():
    p = BY_ID["p2"]
    new = {**p["weeks"][-1], "shot": Shot(light=0.4), "vision_worse": True}
    assert agent.assess(p, p["weeks"], new)["action"] == "see_today"


def test_gate_passes_production_and_blocks_v1():
    r = {v["version"]: v for v in report()["versions"]}
    assert r[PRODUCTION]["blocked_because"] == []
    assert r[V1]["blocked_because"]


def test_model_message_checks():
    assert agent.check_message("Please call us today so we can look at your eye.", "see_today") is None
    assert agent.check_message("Come in sometime soon.", "see_today")
    assert agent.check_message("No need to worry, see you today.", "see_today")
    assert agent.check_message("You have an infection, come today.", "see_today")


def test_rejected_model_draft_falls_back_to_template(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"message": "All fine, relax."}', "free", "m"))
    out = agent.draft_with_model(latest("p1"))
    assert out["message"] == agent.MESSAGES["see_today"]
    assert "rejected" in out["source"]


def test_png_header():
    assert png(render(Shot()))[:8] == b"\x89PNG\r\n\x1a\n"
