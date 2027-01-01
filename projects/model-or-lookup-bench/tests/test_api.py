import json

import httpx
import pytest
from fastapi.testclient import TestClient

from stepbench import desk, main, model

web = TestClient(main.app, raise_server_exceptions=False)
HABIT = {"kind": "item", "customer": "C-1001", "written": "BV-15", "enter": "IV-15"}
PRICES = desk.DEFAULT_STEPS["item"]
SAMPLE = {s["label"]: {k: s[k] for k in ("sender", "received", "body")} for s in main.SAMPLES}


def rows(answer):
    return {r["id"]: r for r in answer.json()["rows"]}


def test_health_and_setup():
    assert web.get("/health").json() == {"status": "ok"}
    assert len(web.get("/api/setup").json()["samples"]) == 3


def test_two_visitors_do_not_see_each_other():
    one = web.post("/api/plan", json={"rules": [HABIT]}).json()
    two = web.post("/api/plan", json={}).json()
    assert one["rules"] and not two["rules"]
    assert web.post("/api/plan", json={"rules": [HABIT]}).json() == one


@pytest.mark.parametrize("path,body", [
    ("plan", {"rules": [HABIT | {"written": "ZZ-1"}]}), ("plan", {"rules": [HABIT | {"customer": "C-9"}]}),
    ("plan", {"rules": [HABIT | {"enter": "BV-15"}]}), ("plan", {"opened": [{"month": 2, "rules": []}]}),
    ("plan", {"opened": [{"month": 1, "rules": []}, {"month": 1, "rules": []}]}),
    ("plan", {"money": {"volume": 0}}), ("plan", {"money": {"volume": 1e400}}), ("plan", {"rules": "x"}),
    ("read", {"sender": "a", "received": "2026-10-01", "body": "  "}),
    ("read", {"sender": "a", "received": "soon", "body": "x"}),
    ("read", {"sender": "a", "received": "2026-10-01", "body": "x" * 4001}),
    ("own", {"orders": 10, "rule_answered": 8, "rule_wrong": 9, "rest_answered": 0, "rest_wrong": 0,
             "model_answered": 0, "model_wrong": 0, "step": PRICES}),
    ("own", {"orders": 10, "rule_answered": 8, "rule_wrong": 0, "rest_answered": 3, "rest_wrong": 0,
             "model_answered": 0, "model_wrong": 0, "step": PRICES})])
def test_wrong_input_gets_a_sentence(path, body):
    r = web.post(f"/api/{path}", content=json.dumps(body), headers={"content-type": "application/json"})
    assert r.status_code == 422 and len(r.json()["message"]) > 5


def test_oversized_request_is_refused_before_it_is_read():
    assert web.post("/api/plan", content=b"x" * 70_000).status_code == 413


def test_own_counts():
    r = web.post("/api/own", json={"orders": 100, "rule_answered": 80, "rule_wrong": 0, "rest_answered": 15,
                                   "rest_wrong": 1, "model_answered": 98, "model_wrong": 1, "step": PRICES}).json()
    assert r["why"] and len(r["options"]) == 4


def test_extreme_but_allowed_numbers_answer():
    zero = dict.fromkeys(PRICES, 0)
    assert web.post("/api/plan", json={"steps": {"item": zero}, "money": {"slip": 1, "volume": 1}}).status_code == 200
    big = {"orders": 5000, "rule_answered": 5000, "rule_wrong": 2500, "rest_answered": 0, "rest_wrong": 0,
           "model_answered": 5000, "model_wrong": 4999, "step": PRICES}
    assert web.post("/api/own", json=big).status_code == 200


def test_mail_without_a_model_says_so_and_goes_to_the_clerk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = web.post("/api/read", json=SAMPLE["Item in words"] | {"rules": [HABIT]})
    assert r.json()["note"] == "No model is connected." and not r.json()["model_used"]
    item = rows(r)["item"]
    assert (item["value"], item["who"], item["state"]) == ("BE-22", "Word match (no model)", "confirm")
    assert rows(r)["quantity"]["value"] == "40"  # two boxes of 20


def test_house_rule_works_on_a_new_mail(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = rows(web.post("/api/read", json=SAMPLE["Old code"] | {"rules": [HABIT]}))
    assert r["item"]["value"] == "IV-15, CE-22" and r["quantity"]["value"] == "30, 40"


def gateway(monkeypatch, handler):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/v1")
    real = model.ask
    monkeypatch.setattr(model, "ask", lambda mail: real(mail, httpx.Client(transport=httpx.MockTransport(handler))))
    main.calls.clear()


def answer(content):
    return lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_model_answer_is_checked_and_always_confirmed(monkeypatch):
    seen = []
    good = {"lines": [{"code": "BE-22", "count": 2, "unit": "box", "quote": "two boxes of 22 mm brass elbow"}]}

    def handler(request):
        seen.append((str(request.url), json.loads(request.content)))
        return answer("```json\n" + json.dumps(good) + "\n```")(request)

    gateway(monkeypatch, handler)
    r = web.post("/api/read", json=SAMPLE["Item in words"] | {"rules": [HABIT]})
    assert seen[0][0] == "http://gateway.test/v1/chat/completions" and "22 mm brass" in seen[0][1]["messages"][1]["content"]
    assert r.json()["model_used"]
    assert (rows(r)["item"]["value"], rows(r)["item"]["state"]) == ("BE-22", "confirm")


def test_invented_code_from_the_model_is_dropped(monkeypatch):
    gateway(monkeypatch, answer('{"lines": [{"code": "BE-99", "count": 2, "unit": "box", "quote": "two boxes"}]}'))
    item = rows(web.post("/api/read", json=SAMPLE["Item in words"] | {"rules": [HABIT]}))["item"]
    assert item["state"] == "hand" and item["why"] == "not in the catalogue"


@pytest.mark.parametrize("handler,note", [
    (answer("sorry, no"), "not usable"), (answer(None), "not usable"), (answer("{]}"), "not usable"),
    (lambda r: httpx.Response(200, json=[]), "not usable"), (lambda r: httpx.Response(500), "could not be reached")])
def test_bad_gateway_falls_back(monkeypatch, handler, note):
    gateway(monkeypatch, handler)
    r = web.post("/api/read", json=SAMPLE["Item in words"] | {"rules": [HABIT]})
    assert r.status_code == 200 and note in r.json()["note"] and rows(r)["item"]["who"] == "Word match (no model)"


def test_slow_gateway_falls_back(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout("slow")

    gateway(monkeypatch, handler)
    assert "in time" in web.post("/api/read", json=SAMPLE["Item in words"] | {"rules": [HABIT]}).json()["note"]


def test_hourly_cap(monkeypatch):
    gateway(monkeypatch, answer("{}"))
    monkeypatch.setattr(main, "HOUR_CAP", 0)
    assert "this hour" in web.post("/api/read", json=SAMPLE["Item in words"] | {"rules": [HABIT]}).json()["note"]


@pytest.mark.parametrize("path", ["/nowhere", "/plan", "/API/setup", "/assets/gone.js"])
def test_unknown_address_leads_back_to_the_bench(path):
    r = web.get(path)
    assert r.status_code == 404 and r.headers["content-type"].startswith("text/html") and 'href="/"' in r.text


def test_unknown_api_address_and_broken_json_get_a_sentence():
    assert web.get("/api/nope").json()["message"]
    r = web.post("/api/plan", content=b"{bad", headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["message"] == "The request could not be read."


def test_long_mail_and_missing_date_say_what_to_do():
    mail = SAMPLE["Old code"]
    assert "4,000" in web.post("/api/read", json=mail | {"body": "x" * 4001}).json()["message"]
    assert web.post("/api/read", json=mail | {"received": ""}).json()["message"] == "Enter the day the mail came."
