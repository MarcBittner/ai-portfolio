import http.client

import pytest
from fastapi.testclient import TestClient

from factcheck import ai
from factcheck.api import SESSIONS, app, sessions, store_for

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sessions.clear()


def incident(key="api"):
    return next(i for i in client.get("/api/state").json()["incidents"] if i["id"] == key)


def send(path, key="api", **body):
    return client.post(f"/api/incidents/{key}/{path}", json=body)


def draft(audience="status_page"):
    return send("draft", audience=audience).json()


def test_an_unsupported_update_is_refused_at_publish_time():
    r = send("publish", audience="status_page", text=incident()["draft"])
    assert r.status_code == 422 and r.json()["findings"]
    assert len(incident()["published"]) == 1


def test_lost_reply_is_reconciled_and_posts_once():
    text = draft()["text"]
    r = send("publish", audience="status_page", text=text)
    assert r.status_code == 424
    assert incident()["pending"] and incident()["overdue_minutes"] > 0
    assert send("publish", audience="status_page", text=text).status_code == 409
    r = send("retry")
    assert r.json()["outcome"] == "already_posted"
    assert incident()["pending"] is None and incident()["overdue_minutes"] == 0
    assert [p["text"] for p in store_for("").status_page.posts.values()] == [text]
    assert send("retry").status_code == 409


def test_lost_request_is_checked_again_before_resending():
    store_for("").status_page.failure = "lost_request"
    text = draft()["text"]
    assert send("publish", audience="status_page", text=text).status_code == 424
    send("reading")
    r = send("retry")
    assert r.status_code == 422 and not store_for("").status_page.posts
    assert incident()["pending"] is None


def test_a_new_reading_makes_the_published_update_wrong_until_corrected():
    text = draft()["text"]
    send("publish", audience="status_page", text=text)
    send("retry")
    assert incident()["correction"] is None
    r = send("reading")
    assert r.status_code == 200
    fix = incident()["correction"]
    assert fix["reasons"] and fix["text"].startswith("Correction")
    assert send("publish", audience="status_page", text=fix["text"]).status_code == 200
    assert incident()["correction"] is None
    assert send("reading").status_code == 409


def test_legal_sign_off_releases_the_data_incident():
    text = send("draft", "export", audience="customers").json()["text"]
    assert send("publish", "export", audience="customers", text=text).status_code == 422
    assert send("signoff", "export", audience="customers", text=text).status_code == 200
    assert send("publish", "export", audience="customers", text=text + " Thanks.").status_code == 422
    assert send("publish", "export", audience="customers", text=text).status_code == 200
    assert send("signoff", "api", audience="customers", text=text).status_code == 409


def test_legal_is_not_asked_to_sign_a_draft_that_fails_the_check():
    r = send("signoff", "export", audience="customers", text=incident("export")["draft"])
    assert r.status_code == 422 and [f["rule"] for f in r.json()["findings"]] == ["data"]
    assert incident("export")["legal_signoff"] is None


def test_model_text_is_used_only_when_it_passes(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    good = "API requests in US East are failing for some customers. Next update by 15:10 UTC."
    monkeypatch.setattr(ai, "gateway", lambda system, prompt: (good, "test-model"))
    assert draft() == {"text": good, "source": "model", "label": "test-model", "note": ""}
    monkeypatch.setattr(ai, "gateway", lambda system, prompt: ("It is all resolved.", "test-model"))
    d = draft()
    assert d["source"] == "rules" and "resolved" in d["note"]


def test_model_failure_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    d = draft()
    assert d["source"] == "rules" and "unavailable" in d["note"].lower()


def test_health_unknown_ids_and_bad_input():
    assert client.get("/health").status_code == 200
    assert send("check", "nope", audience="status_page", text="x").status_code == 404
    assert send("check", audience="fax", text="x").status_code == 422
    assert send("check", audience="status_page", text="x" * 5000).status_code == 422
    assert client.get("/").status_code == 200


def test_the_same_update_pressed_twice_is_sent_once():
    text = draft("customers")["text"]
    assert send("publish", audience="customers", text=text).status_code == 200
    r = send("publish", audience="customers", text=text)
    assert r.status_code == 409 and "already sent" in r.json()["detail"]
    assert len(incident()["published"]) == 2


def test_the_clock_runs_to_the_time_customers_were_promised():
    assert send("publish", audience="customers", text=draft("customers")["text"]).status_code == 200
    assert "Next update by 15:05 UTC" in incident()["published"][0]["text"]
    assert incident()["due"] == "15:05"


def test_every_incident_shows_the_update_its_clock_counts_from():
    for i in client.get("/api/state").json()["incidents"]:
        assert i["last_update"] == i["published"][0]["at"]
        assert f"by {i['due']} UTC" in i["published"][0]["text"]
        assert i["correction"] is None


def test_each_fact_names_its_source_and_a_new_reading_updates_it():
    assert all(f["source"] for i in client.get("/api/state").json()["incidents"] for f in i["facts"])
    send("reading")
    now = client.get("/api/state").json()["now"]
    assert now in next(f["source"] for f in incident()["facts"] if f["name"] == "Failing now")


def test_visitors_do_not_disturb_each_other_and_old_copies_are_dropped():
    a, b = {"x-session": "a"}, {"x-session": "b"}
    client.post("/api/incidents/api/reading", headers=a)
    assert client.get("/api/state", headers=a).json()["now"] == "14:44"
    assert client.get("/api/state", headers=b).json()["now"] == "14:40"
    for n in range(SESSIONS + 5):
        client.get("/api/state", headers={"x-session": str(n)})
    assert len(sessions) == SESSIONS


def test_a_malformed_time_is_a_finding_not_a_crash():
    r = send("check", audience="status_page", text="API requests. Next update by 15:10pm.")
    assert r.status_code == 200 and [f["rule"] for f in r.json()["findings"]] == ["next_update"]


def test_a_gateway_that_speaks_nonsense_falls_back(monkeypatch):
    def broken(system, prompt):
        raise http.client.BadStatusLine("junk")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(ai, "gateway", broken)
    assert draft()["source"] == "rules"
