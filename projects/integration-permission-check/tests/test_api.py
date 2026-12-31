from fastapi.testclient import TestClient

from permcheck.api import app

client = TestClient(app)


def test_health_and_the_page():
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert page.status_code == 200 and "Check this automation" in page.text
    for asset in ("app.js", "style.css"):
        assert client.get(f"/static/{asset}").status_code == 200


def test_the_automations_are_listed_with_their_calls_and_the_source_date():
    body = client.get("/api/automations").json()
    assert [a["id"] for a in body["automations"]] == ["invoices", "digest", "requests", "starter"]
    assert body["downloaded"] == "2026-12-31"
    assert body["automations"][1]["asks"][-1] == "Send mail as any user"


def test_check_is_stateless_so_one_visitor_does_not_change_what_another_sees():
    first = client.post("/api/check", json={"automation": "invoices"}).json()
    client.post("/api/check", json={"automation": "invoices", "held": []})
    assert client.post("/api/check", json={"automation": "invoices"}).json() == first


def test_bad_input_is_refused_and_the_next_request_works():
    for body in (
        {"automation": "nothing"},
        {"automation": "invoices", "held": ["Mail.Everything"]},
        {"automation": "invoices", "held": ["x" * 200]},
        {"automation": "invoices", "held": ["Mail.Read"] * 100},
    ):
        assert client.post("/api/check", json=body).status_code == 422, body
    assert client.post("/api/check", json={"automation": "invoices"}).status_code == 200
