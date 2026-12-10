from fastapi.testclient import TestClient

from mandate_api.api import app

PAN = "4111111111111111"
c = TestClient(app)


def test_full_flow_never_returns_the_card_number():
    h = {"x-session": "flow"}
    bodies = []

    def post(path, json=None, **headers):
        r = c.post(path, json=json, headers=h | headers)
        bodies.append(r.text)
        return r.json()

    card = post("/v1/cards", {"pan": PAN})
    cid = card["card_id"]
    post(f"/v1/cards/{cid}/verify", post(f"/demo/device/{cid}?kind=card"))
    m = post("/v1/mandates", {"card_id": cid, "agent": "shopper", "merchants": ["greenbasket"], "per_purchase_cents": 6000,
                              "total_cents": 15000, "confirm_over_cents": 5000})
    post(f"/v1/mandates/{m['mandate_id']}/approve", post(f"/demo/device/{cid}?kind=mandate&ref={m['mandate_id']}"))
    i = post("/v1/intents", {"mandate_id": m["mandate_id"], "agent": "shopper", "merchant": "greenbasket", "amount_cents": 5500,
                             "description": f"card {PAN}"}, **{"idempotency-key": "a"})
    assert i["status"] == "needs_confirmation"
    post(f"/v1/intents/{i['intent_id']}/confirm", post(f"/demo/device/{cid}?kind=intent&ref={i['intent_id']}"))
    cg = post(f"/v1/intents/{i['intent_id']}/cryptogram")
    pay = {"intent_id": i["intent_id"], "merchant": "greenbasket", "amount_cents": 5500, "cryptogram": cg["cryptogram"]}
    assert post("/v1/network/authorize", pay)["result"] == "authorized"
    assert post("/v1/network/authorize", pay)["result"] == "declined"
    bodies.append(c.get("/demo/traces", headers=h).text)
    assert all(PAN not in b for b in bodies)
    assert 'operation="network.authorize",outcome="authorized"' in c.get("/metrics", headers=h).text


def test_validation_errors_do_not_echo_input():
    r = c.post("/v1/cards", json={"pan": PAN * 3})
    assert r.status_code == 422 and PAN not in r.text


def test_pages_load():
    assert c.get("/health").json()["ok"]
    assert "mandate" in c.get("/").text
    assert c.get("/demo/eval").json()["gate"] == "pass"
