import pytest

from refreshdesk import model, ops


def test_seed_problems_are_visible():
    s = ops.new_state()
    assert ops.drift(s, "staging") == ["rule"]
    assert ops.drift(s, "dev") == ["logs"]
    assert ops.blocked_users(s, "dev")
    assert not s["envs"]["staging"]["masked"]


def test_refresh_refuses_to_overwrite_hand_edits_unless_told():
    s = ops.new_state()
    with pytest.raises(ops.Refused, match="Validation rule"):
        ops.refresh(s, "staging")
    ops.refresh(s, "staging", discard=True)
    assert ops.drift(s, "staging") == []


def test_refresh_masks_and_disables_outbound():
    s = ops.new_state()
    s["envs"]["dev"]["outbound"] = "on"
    ops.refresh(s, "dev", discard=True)
    box = s["envs"]["dev"]
    assert ops.leaked(box["cases"]) == 0
    assert box["outbound"] == "off" and "test" in box["lab_feed"]
    assert box["values"]["flow"] == model.CANDIDATE["flow"]
    assert s["envs"]["production"]["cases"][0]["name"] == model.CASES[0]["name"]


def test_production_cannot_be_refreshed():
    with pytest.raises(ops.Refused):
        ops.refresh(ops.new_state(), "production")


def test_sign_in_problems_after_refresh_can_all_be_fixed():
    s = ops.new_state()
    ops.refresh(s, "dev", discard=True)
    codes = {u["id"]: [p["code"] for p in u["problems"]] for u in ops.blocked_users(s, "dev")}
    assert codes == {"u2": ["email"], "u3": ["ip", "permset"], "u4": ["frozen"]}
    for uid, problems in codes.items():
        for code in problems:
            ops.fix_user(s, "dev", uid, code)
    assert ops.blocked_users(s, "dev") == []
    assert s["envs"]["production"]["users"][3]["frozen"] is True


def test_fix_must_match_an_open_problem():
    with pytest.raises(ops.Refused):
        ops.fix_user(ops.new_state(), "dev", "u5", "frozen")


def test_release_path_needs_clean_fresh_staging_and_a_second_person():
    s = ops.new_state()
    with pytest.raises(ops.Refused, match="hand edits"):
        ops.release(s, "staging")
    with pytest.raises(ops.Refused, match="staging first"):
        ops.release(s, "production", "D. Alvarez")
    ops.refresh(s, "staging", discard=True)
    ops.release(s, "staging")
    with pytest.raises(ops.Refused, match="second person"):
        ops.release(s, "production", model.CHANGE["author"])
    ops.release(s, "production", "D. Alvarez")
    assert s["envs"]["production"]["values"]["flow"] == "version 8"
    assert ops.drift(s, "production") == []
    assert "release" in ops.audit_csv(s)
    with pytest.raises(ops.Refused, match="already"):
        ops.release(s, "production", "D. Alvarez")


def test_refresh_keeps_work_that_is_in_git():
    s = ops.new_state()
    ops.capture(s, "staging", "rule")
    ops.refresh(s, "staging")
    assert ops.drift(s, "staging") == []
    assert "edited by hand" in s["envs"]["staging"]["values"]["rule"]


def test_saving_a_hand_edit_clears_drift_but_never_for_production():
    s = ops.new_state()
    ops.capture(s, "staging", "rule")
    assert ops.drift(s, "staging") == []
    s["envs"]["production"]["values"]["logs"] = "1 day"
    with pytest.raises(ops.Refused):
        ops.capture(s, "production", "logs")
    ops.revert(s, "production", "logs")
    assert ops.drift(s, "production") == []


def test_csv_neutralises_formulas():
    s = ops.new_state()
    ops.log(s, "=cmd", "x", "y")
    assert "'=cmd" in ops.audit_csv(s)
