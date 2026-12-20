import pytest

from strangler import legacy, modern, router


@pytest.fixture(autouse=True)
def fresh():
    router.reset()


def sess(user):
    return legacy.login(user)


def test_legacy_lets_any_user_read_any_student():
    code, body = router.handle_progress(sess("mr.gold"), "S100")
    assert code == 200 and body["data"]["GUARD_EMAIL"] == "t.okafor@example.org"


def test_modern_denies_student_outside_roster():
    router.set_mode("student.progress", "modern")
    code, body = router.handle_progress(sess("mr.gold"), "S100")
    assert code == 403 and "roster" in body["error"]


def test_modern_masks_guardian_email_for_teacher_and_hides_pii_for_admin():
    router.set_mode("student.progress", "modern")
    _, t = router.handle_progress(sess("ms.rivera"), "S100")
    assert t["data"]["guardian_email"] == "t***@example.org" and "name" in t["data"]
    _, a = router.handle_progress(sess("dir.patel"), "S100")
    assert not {"name", "birth_date", "guardian_email"} & set(a["data"])
    assert "teacher_id" not in a["data"]


def test_shadow_reports_access_difference_and_seeded_drift():
    router.set_mode("student.progress", "shadow")
    _, gap = router.handle_progress(sess("mr.gold"), "S100")
    assert gap["served_by"] == "legacy" and gap["shadow"]["access_difference"]
    _, drift = router.handle_progress(sess("ms.rivera"), "S101")
    assert drift["shadow"]["field_deltas"] == [{"field": "reading_level", "legacy": 810, "modern": 800}]
    assert router.STATE.shadow_mismatches == 2


def test_clean_shadow_has_no_mismatch():
    router.set_mode("student.progress", "shadow")
    _, ok = router.handle_progress(sess("ms.rivera"), "S100")
    assert ok["shadow"]["field_deltas"] == [] and router.STATE.shadow_mismatches == 0


def test_rollback_returns_to_legacy_and_audit_records_each_call():
    router.set_mode("student.progress", "modern")
    s = sess("ms.rivera")
    router.handle_progress(s, "S100")
    router.set_mode("student.progress", "legacy")
    _, body = router.handle_progress(s, "S100")
    assert body["served_by"] == "legacy" and len(router.STATE.audit) == 2


def test_invalid_mode_and_session():
    assert router.set_mode("student.progress", "bogus") is None
    assert router.handle_progress("nope", "S100")[0] == 401


def test_token_claims_map_legacy_roles_to_scopes():
    tok = modern.issue_token({"name": "dir.patel", "role": "DISTRICT_ADMIN", "tchr": "", "dist": "D1"})
    assert modern.claims(tok)["scopes"] == ["progress:read"]
