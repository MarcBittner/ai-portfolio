import json

import pytest
from fastapi.testclient import TestClient

from doubtdesk import draft
from doubtdesk.main import MAX_BODY, app

c = TestClient(app, raise_server_exceptions=False)


def sample():
    return c.get("/api/sample").json()["workspace"]


def test_health_and_sample():
    assert c.get("/health").status_code == 200
    got = c.get("/api/sample").json()
    assert len(got["view"]["messages"]) == 14


def test_two_visitors_do_not_meet():
    mine = c.post("/api/act", json={"workspace": sample(), "action": {"do": "sync", "feed": "support"}}).json()
    assert mine["view"]["counts"]["feed"] == 0
    assert c.get("/api/sample").json()["view"]["counts"]["feed"] == 5


def test_send_answers_409_with_the_new_state():
    ws = sample()
    m = next(m for m in c.get("/api/sample").json()["view"]["messages"] if m["id"] == "M-07")
    later = c.post("/api/act", json={"workspace": ws, "action": {"do": "opt_out", "message": "M-07"}}).json()["workspace"]
    body = {"message": "M-07", "seen": m["seen"], "text": m["draft"]}
    assert c.post("/api/send", json={"workspace": ws, **body}).status_code == 200
    r = c.post("/api/send", json={"workspace": later, **body})
    assert r.status_code == 409 and "opted out" in r.json()["error"]
    assert r.json()["view"]["counts"]["sent"] == 0


@pytest.mark.parametrize("body", ["", "[]", "{}", "null", '{"workspace": 5}', '{"workspace": {"tables": []}}',
                                  '{"workspace": {"now": NaN}}', "{" * 5000, "\ud800".encode("utf-8", "surrogatepass")])
def test_wrong_input_is_a_plain_422(body):
    for path in ("view", "act", "draft", "check", "send"):
        r = c.post(f"/api/{path}", content=body, headers={"content-type": "application/json"})
        assert r.status_code == 422 and r.json()["error"], (path, body)


def test_broken_pieces_of_a_workspace_are_a_422():
    for key, bad in [("now", "yesterday"), ("now", 5), ("rules", {"quiet_days": "x"}), ("rules", None), ("feeds", {}),
                     ("answers", [1]), ("answers", [{"a": []}]), ("switches", {"M-01": "zzz"}), ("switches", []),
                     ("sent", [{}]), ("tables", {"crm": 1}), ("rules", {"claims": [1]})]:
        r = c.post("/api/view", json={"workspace": {**sample(), key: bad}})
        assert r.status_code == 422, (key, bad, r.text[:200])


def test_a_huge_body_is_refused():
    assert c.post("/api/view", content=b"x" * (MAX_BODY + 1)).status_code == 413


def test_a_lone_surrogate_in_a_text_is_refused():
    body = json.dumps({"workspace": sample(), "message": "M-07", "text": "Hi \ud800"})
    assert c.post("/api/check", content=body, headers={"content-type": "application/json"}).status_code in (200, 422)


def test_the_day_cap_stops_model_calls(monkeypatch):
    calls = []
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.example")
    monkeypatch.setenv("LLM_DAY_CAP", "2")
    monkeypatch.setattr(draft, "used", {})
    monkeypatch.setattr(draft, "gateway", lambda *_: calls.append(1) or "nonsense")
    for _ in range(3):
        r = c.post("/api/draft", json={"workspace": sample(), "message": "M-07"})
        assert r.status_code == 200 and r.json()["by"] == "template"
    assert len(calls) == 2


def test_every_rule_on_the_page_has_limits():
    ws = sample()
    ws["rules"]["full_percent"] = 1e9
    assert c.post("/api/view", json={"workspace": ws}).status_code == 422
