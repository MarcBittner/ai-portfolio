import pytest

from board_gov import auth


def test_totp_matches_rfc6238_vector():
    secret = b"12345678901234567890"
    assert auth.totp(secret, at=59, digits=8) == "94287082"
    assert auth.totp(secret, at=1111111109, digits=8) == "07081804"


def test_verify_totp_window_and_wrong_code():
    secret = auth.totp_secret_for("a@example.test")
    now = 1_700_000_000
    assert auth.verify_totp(secret, auth.totp(secret, at=now), at=now)
    assert auth.verify_totp(secret, auth.totp(secret, at=now - 30), at=now)
    assert not auth.verify_totp(secret, auth.totp(secret, at=now - 120), at=now)
    assert not auth.verify_totp(secret, "000000", at=now)


def test_pending_token_never_resolves_as_session():
    s = auth.Sessions()
    pending = s.start("u1")
    assert s.resolve(pending) is None
    token = s.finish(pending)
    assert s.resolve(token) == "u1"
    assert s.finish(pending) is None


def test_session_and_pending_expire():
    t = [0.0]
    s = auth.Sessions(clock=lambda: t[0])
    pending = s.start("u1")
    t[0] = auth.PENDING_TTL + 1
    assert s.finish(pending) is None
    t[0] = 0
    token = s.finish(s.start("u1"))
    t[0] = auth.SESSION_TTL + 1
    assert s.resolve(token) is None


def test_lockout_after_failures_then_clears():
    t = [0.0]
    s = auth.Sessions(clock=lambda: t[0])
    for _ in range(auth.MAX_FAILURES):
        s.fail("x")
    assert s.locked("x")
    t[0] = auth.LOCKOUT_SECONDS + 1
    assert not s.locked("x")


@pytest.mark.parametrize("pw", ["", "demo", "demo-pass "])
def test_wrong_password_hashes_differ(pw):
    assert auth.hash_password(pw, b"s") != auth.hash_password("demo-pass", b"s")
