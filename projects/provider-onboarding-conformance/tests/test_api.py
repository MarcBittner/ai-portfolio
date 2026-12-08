import json

import pytest
from fastapi.testclient import TestClient

from provider_onboarding import api, narrate
from provider_onboarding.workbench import CANDIDATE_SPEC


@pytest.fixture()
def c():
    api._sessions.clear()
    return TestClient(api.app, headers={"x-session": "t1"})


def test_health_and_page(c):
    assert c.get("/health").json()["status"] == "ok"
    html = c.get("/").text
    assert "Provider onboarding workbench" in html and "Technical details" in html


def test_guided_path_end_to_end(c):
    st = c.get("/api/state").json()
    assert len(st["fleet"]) == 4 and len(st["samples"]) == 8
    r = c.post("/api/onboard", json={"spec": st["candidate_spec"]}).json()
    assert r["ready"] and r["caps"]["tools"] == "via adapter"
    assert c.post("/api/onboard/go-live").status_code == 200
    d = c.post("/api/request", json={"model": "acme/chat-70b", "prompt": "hello"}).json()
    assert d["served_by"] and d["policy"]["allowed"]
    c.post(f"/api/fleet/{d['ranked_first']}/fault", json={"mode": "outage"})
    d2 = c.post("/api/request", json={"model": "acme/chat-70b", "prompt": "hello"}).json()
    assert len(d2["attempts"]) == 2 and d2["attempts"][0]["status"] == 503
    assert c.post(f"/api/replay/{d2['id']}").json()["match"]
    blocked = c.post("/api/request", json={"model": "acme/frontier-x", "prompt": "hi"}).json()
    assert blocked["policy"]["rule"] == "embargo-preview-only"
    a = c.get("/api/analytics").json()
    assert a["requests"] == 3 and a["blocked"] == 1 and a["fallbacks"] == 1
    assert len(c.get("/api/log").json()) == 3


def test_errors_are_clean_http(c):
    assert c.post("/api/onboard", json={"spec": "{"}).status_code == 422
    assert c.post("/api/onboard/go-live").status_code == 404
    bad = {**CANDIDATE_SPEC, "quirks": ["tools_ignored"]}
    c.post("/api/onboard", json={"spec": json.dumps(bad)})
    assert c.post("/api/onboard/go-live").status_code == 409
    assert c.post("/api/request", json={"model": "m", "prompt": "x", "sort": "zzz"}).status_code == 422
    assert c.post("/api/fleet/nope/fault", json={"mode": "outage"}).status_code == 404
    assert c.post("/api/onboard/gateway").status_code == 404
    assert c.post("/api/replay/99").status_code == 404


def test_sessions_are_isolated(c):
    c.post("/api/fleet/nimbus/fault", json={"mode": "outage"})
    other = TestClient(api.app, headers={"x-session": "t2"})
    assert other.get("/api/state").json()["faults"]["nimbus"] == "none"
    c.post("/api/reset")
    assert c.get("/api/state").json()["faults"]["nimbus"] == "none"


def report_for(spec=CANDIDATE_SPEC):
    from provider_onboarding.sim import SimProvider, parse_spec
    from provider_onboarding.targets import SimTarget
    from provider_onboarding.workbench import build_report
    s = parse_spec(spec)
    return build_report(s, SimTarget(SimProvider(s)))


def test_brief_without_gateway_is_template(c):
    out = c.post("/api/onboard/brief", json={"report": report_for()}).json()
    assert out["source"] == "template" and "ready for day-zero launch" in out["text"]


def test_brief_accepts_model_text_only_when_citations_are_real(gateway):
    url, handler = gateway
    rep = report_for()
    handler.reply = "Stratus is ready; the adapter absorbs [tools.args_json] and [stream.done]."
    ok = narrate.brief(rep, url, "v")
    assert ok["source"] == "model" and ok["tier"].startswith("fallback")
    handler.reply = "Stratus is ready, trust me, [made.up_check] is fine."
    bad = narrate.brief(rep, url, "v")
    assert bad["source"] == "template" and "unknown ids" in bad["note"]
    handler.reply = "Looks great to me."
    assert "cites no check id" in narrate.brief(rep, url, "v")["note"]


def test_brief_survives_unreachable_gateway():
    out = narrate.brief(report_for(), "http://127.0.0.1:9", "v")
    assert out["source"] == "template" and "unreachable" in out["note"]


def test_brief_rejects_claims_that_contradict_the_report(gateway):
    url, handler = gateway
    blocked = report_for({**CANDIDATE_SPEC, "quirks": ["tools_ignored"]})
    assert blocked["blockers"] == ["tools.call"]
    handler.reply = "Stratus is ready to launch; [tools.call] looks fine. Launch ready: True."
    out = narrate.brief(blocked, url, "v")
    assert out["source"] == "template" and "claims readiness" in out["note"]
    handler.reply = "Launch is blocked, see [chat.shape]."
    assert "does not cite a blocking check" in narrate.brief(blocked, url, "v")["note"]
    handler.reply = "Not ready: the provider ignores tools, [tools.call]."
    assert narrate.brief(blocked, url, "v")["source"] == "model"
    handler.reply = "Stratus is not ready, [chat.shape] failed."
    assert "blocked/not ready" in narrate.brief(report_for(), url, "v")["note"]
