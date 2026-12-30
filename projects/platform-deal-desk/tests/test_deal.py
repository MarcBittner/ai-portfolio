from fastapi.testclient import TestClient

from dealdesk import deal
from dealdesk.api import app

client = TestClient(app)
TERMS = {"fee": 60000, "rewards_cost": 10000, "media": 10000, "impressions": 10_000_000, "ctr_pct": 2,
         "install_pct": 10, "incremental_pct": 50, "d30_pct": 20, "target_cost": 40}


def evaluate(deal_id="chat-hub", mechanics=(), **terms):
    return client.post(f"/api/deals/{deal_id}/evaluate",
                       json={"terms": {**TERMS, **terms}, "mechanics": list(mechanics)})


def test_evaluate_gives_cost_per_retained_and_the_highest_fee():
    r = evaluate().json()
    assert r["base"]["retained"] == 2000 and r["base"]["cost_per_retained"] == 40
    assert r["base"]["max_fee"] == 60000 and r["low"]["max_fee"] == 20000
    assert r["verdict"] == "guarantee"


def test_verdict_moves_with_the_fee():
    assert evaluate(fee=20000).json()["verdict"] == "sign"
    assert evaluate(fee=60001).json()["verdict"] == "counter"
    assert evaluate(ctr_pct=0).json()["verdict"] == "walk"


def test_same_mechanic_is_blocked_on_one_platform_and_clear_on_another():
    blocked = evaluate("loop-creators", ["reward_follow"]).json()["policy"][0]
    clear = evaluate("live-drops", ["reward_follow"]).json()["policy"][0]
    assert blocked["level"] == "blocked" and clear["level"] == "clear"


def test_brief_is_refused_while_the_platform_blocks_something():
    body = {"terms": TERMS, "mechanics": ["reward_follow"]}
    assert client.post("/api/deals/loop-creators/brief", json=body).status_code == 409
    ok = client.post("/api/deals/loop-creators/brief", json={**body, "mechanics": ["paid_creators"]})
    assert "paid-partnership label" in ok.json()["text"]


def test_review_takes_the_make_good_off_the_cost():
    d = deal.get("ping-stickers")
    short = d["terms"]["impressions"] // 2
    r = deal.review(d, {"impressions": short, "ctr_pct": 1.0, "install_pct": 15, "d30_pct": 16})
    assert r["make_good"] == 35000 and r["actual"]["cost"] == 65000
    assert r["call"] == "Do not renew in this form."


def test_board_flags_overdue_and_missing_next_step():
    rows = {r["id"]: r for r in client.get("/api/board").json()["deals"]}
    assert "Next step 3 days overdue" in rows["chat-hub"]["flags"]
    assert "No next step" in rows["board-ama"]["flags"]


def test_bad_input_is_named():
    r = evaluate(d30_pct=101)
    assert r.status_code == 422 and "d30_pct" in r.text
    assert evaluate(mechanics=["nope"]).status_code == 422
    assert evaluate("nope").status_code == 404
    assert client.get("/api/delivered/chat-hub").status_code == 404
