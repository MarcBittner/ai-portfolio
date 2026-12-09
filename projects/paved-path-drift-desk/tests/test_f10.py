import io
import urllib.error

import pytest

from driftdesk import gateway, program

ECHO = ("1. 15 open, 6 critical, past deadline 10: 1. Shared pipeline with pinned steps and a read-only token "
        "(risk_points=17, effort_weeks=2, teams=1) 2. 2. Secrets come from a secret manager at run time "
        "(risk_points=20, effort_weeks=3, teams=2) 3. 3. Role module that only grants named actions "
        "(risk_points=35, effort_weeks=6, teams=4)")


@pytest.mark.parametrize("body,shown", [
    (b'{"error": {"message": "small fallback model is busy, try again shortly", "limit": "busy"}}',
     "small fallback model is busy, try again shortly"),
    (b"<html>", "busy or rate-limited"),
])
def test_429_shows_the_gateways_own_reason(monkeypatch, body, shown):
    def refuse(*a, **k):
        raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO(body))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr("urllib.request.urlopen", refuse)
    with pytest.raises(gateway.GatewayError) as e:
        gateway.chat("s", "p")
    assert shown in str(e.value) and "per visitor" not in str(e.value)


def test_memo_rejects_a_numbered_echo_of_the_facts(monkeypatch):
    sent = []
    monkeypatch.setattr(program.gateway, "chat", lambda system, facts, *a, **k: (sent.append(facts) or ECHO, "fallback", "small"))
    out = program.memo(True)
    assert out["by"] == "template" and "list" in out["model"]["rejected"]
    assert "\n1. " not in sent[0]


def test_memo_accepts_prose_with_a_number_before_a_full_stop(monkeypatch):
    prose = "Past deadline: 10. Build the Shared pipeline first, 17 points in 2 weeks."
    monkeypatch.setattr(program.gateway, "chat", lambda *a, **k: (prose, "fallback", "small"))
    assert program.memo(True)["by"] == "model"
