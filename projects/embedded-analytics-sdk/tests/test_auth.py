import pytest

from embedded_analytics import auth


def test_roundtrip():
    assert auth.verify(auth.mint("t_halcyon")) == "t_halcyon"


def test_tampered_tenant_fails():
    import base64
    import json

    body, sig = auth.mint("t_halcyon").split(".")
    claims = json.loads(base64.urlsafe_b64decode(body))
    claims["t"] = "t_brightwire"
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()
    with pytest.raises(auth.TokenError, match="signature"):
        auth.verify(f"{forged}.{sig}")


def test_expired():
    with pytest.raises(auth.TokenError, match="expired"):
        auth.verify(auth.mint("t_halcyon", now=1000), now=1000 + auth.TTL + 1)


@pytest.mark.parametrize("tok", ["", "abc", "a.b", "a.b.c"])
def test_malformed(tok):
    with pytest.raises(auth.TokenError):
        auth.verify(tok)


def test_unknown_tenant_cannot_be_minted():
    with pytest.raises(auth.TokenError):
        auth.mint("t_other")
