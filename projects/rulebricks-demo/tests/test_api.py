import uuid

from fastapi.testclient import TestClient

from rulebricks_demo import ask
from rulebricks_demo.api import app

ORDER = {"tier": "gold", "total": 750, "region": "east", "promo": "none"}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_root_serves_a_page(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


def test_state_returns_the_seed(client):
    s = client.get("/api/state").json()
    assert s["company"] == "Ridgeline Outfitters"
    assert len(s["rows"]) == 12 and len(s["cases"]) == 8 and len(s["versions"]) == 4
    assert s["orders"] == 5000 and s["draft"] == 4 and s["live"] == 3
    assert s["check"]["clean"]
    assert all(r["expr"] for r in s["rows"])
    assert [c["id"] for c in s["diff"]["changed"]] == ["r04", "r10"]


def test_evaluate_highlights_the_matched_row(client):
    r = client.post("/api/evaluate", json={"input": ORDER}).json()
    assert r["outcome"]["matched_n"] == 6 and r["outcome"]["discount_pct"] == 10
    assert r["eval_ms"] >= 0 and r["trace"][-1]["hit"]


def test_evaluate_rejects_unknown_values(client):
    assert client.post("/api/evaluate", json={"input": {**ORDER, "tier": "diamond"}}).status_code == 422


def test_edit_row_backtest_flips_and_moves_revenue(client):
    r = client.put("/api/draft/rows/r06", json={"discount": 14})
    assert r.status_code == 200
    bt = client.post("/api/backtest", json={}).json()
    assert bt["orders"] == 5000 and bt["flipped"] > 0 and bt["revenue_delta"] != 0
    assert bt["flipped_orders"][0]["after"]["matched_row"]
    assert any(c["id"] == "r06" for c in bt["diff"]["changed"])


def test_backtest_of_seed_draft_shows_the_v3_to_v4_change(client):
    bt = client.post("/api/backtest", json={"base": 3, "candidate": 4}).json()
    assert bt["flipped"] > 0 and bt["revenue_delta"] < 0
    assert {c["id"] for c in bt["diff"]["changed"]} == {"r04", "r10"}


def test_publish_blocked_by_failing_case_names_the_row(client):
    client.put("/api/draft/rows/r06", json={"discount": 14})
    r = client.post("/api/publish")
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["blocked"] and "row 6" in d["message"] and "Gold, $500 to $1,000" in d["message"]
    assert [f["id"] for f in d["failing"]] == ["c3"]


def test_publish_blocked_by_table_gap(client):
    client.put("/api/draft/rows/r12", json={"total_max": 1200})
    r = client.post("/api/publish")
    assert r.status_code == 409 and "gap" in r.json()["detail"]["message"]


def test_publish_then_call_v4(client):
    assert client.post("/decisions/discounts/v4", json=ORDER).status_code == 409
    client.put("/api/draft/rows/r10", json={"discount": 6})
    p = client.post("/api/publish")
    assert p.status_code == 200 and p.json()["endpoint"] == "/decisions/discounts/v4"
    r = client.post("/decisions/discounts/v4", json=ORDER)
    assert r.status_code == 200
    assert (r.json()["discount_pct"], r.json()["approval_required"], r.json()["matched_row"]) == (10, False, "r06")
    st = client.get("/api/state").json()
    assert st["live"] == 4 and st["draft"] == 5


def test_published_older_version_is_callable_and_unknown_is_404(client):
    assert client.post("/decisions/discounts/v3", json=ORDER).json()["discount_pct"] == 10
    assert client.post("/decisions/discounts/v9", json=ORDER).status_code == 404


def test_accept_current_updates_a_case(client):
    client.put("/api/draft/rows/r06", json={"discount": 14})
    cases = client.post("/api/cases/c3/accept-current").json()["cases"]
    assert all(c["ok"] for c in cases)
    assert client.post("/api/publish").status_code == 200


def test_ask_overlap_is_rejected_and_accept_refuses(client):
    r = client.post("/api/ask", json={"text": "give gold customers 12% over $500"}).json()
    assert r["parser"] == "Rules engine (no model)"
    v = r["verdict"]
    assert not v["ok"] and v["kind"] == "overlap" and v["overlap_rows"] == [5, 6]
    assert "row 5" in v["message"] and "row 6" in v["message"]
    a = client.post("/api/ask/accept", json={"proposal": r["proposal"]})
    assert a.status_code == 409
    assert len(client.get("/api/state").json()["rows"]) == 12


def test_ask_replace_accepts_and_keeps_the_table_clean(client):
    r = client.post("/api/ask", json={"text": "give gold customers 12% over $1,000"}).json()
    assert r["verdict"]["ok"] and r["verdict"]["kind"] == "replace"
    assert client.post("/api/ask/accept", json={"proposal": r["proposal"]}).status_code == 200
    st = client.get("/api/state").json()
    assert st["rows"][4]["discount"] == 12 and st["check"]["clean"]


def test_ask_carve_splits_a_row(client):
    r = client.post("/api/ask", json={"text": "give platinum customers in the west 14% over $1,000"}).json()
    assert r["verdict"]["ok"] and r["verdict"]["kind"] == "carve"
    assert client.post("/api/ask/accept", json={"proposal": r["proposal"]}).status_code == 200
    st = client.get("/api/state").json()
    assert len(st["rows"]) > 12 and st["check"]["clean"]
    out = client.post("/api/evaluate", json={"input": {"tier": "platinum", "total": 2000, "region": "west", "promo": "none"}}).json()
    assert out["outcome"]["discount_pct"] == 14
    out = client.post("/api/evaluate", json={"input": {"tier": "platinum", "total": 2000, "region": "east", "promo": "none"}}).json()
    assert out["outcome"]["discount_pct"] == 15


def test_ask_fills_a_real_gap(client):
    client.put("/api/draft/rows/r12", json={"total_max": 1200})
    r = client.post("/api/ask", json={"text": "give bronze customers 2% from $1,200 under $1,500 with no code or vip"}).json()
    assert r["verdict"]["ok"], r
    assert client.post("/api/ask/accept", json={"proposal": r["proposal"]}).status_code == 200
    assert client.get("/api/state").json()["check"]["clean"]


def test_ask_without_percent_is_an_error(client):
    assert "error" in client.post("/api/ask", json={"text": "make gold customers happy"}).json()


def test_ask_model_path_is_validated_by_code(client, monkeypatch):
    monkeypatch.setattr(
        ask, "_gateway_chat",
        lambda s, p: '{"tier": ["gold"], "total_min": 500, "discount": 12, "approval": null}',
    )
    r = client.post("/api/ask", json={"text": "gold 12 over 500", "use_model": True}).json()
    assert r["parser"] == "Model proposes, code validates"
    assert not r["verdict"]["ok"] and r["verdict"]["kind"] == "overlap"


def test_ask_model_unavailable_reports_plainly(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/ask", json={"text": "give gold 5%", "use_model": True}).json()
    assert "rules engine" in r["error"]


def test_sessions_are_isolated_and_reset(client):
    client.put("/api/draft/rows/r06", json={"discount": 14})
    other = TestClient(app)
    other.headers["x-session"] = uuid.uuid4().hex
    assert other.get("/api/state").json()["rows"][5]["discount"] == 10
    assert client.get("/api/state").json()["rows"][5]["discount"] == 14
    client.post("/api/reset")
    assert client.get("/api/state").json()["rows"][5]["discount"] == 10


def test_edit_validation(client):
    assert client.put("/api/draft/rows/r06", json={"discount": 99}).status_code == 422
    assert client.put("/api/draft/rows/nope", json={"discount": 1}).status_code == 404


def test_publish_blocked_banner_says_blocked_once(client):
    from pathlib import Path

    client.put("/api/draft/rows/r06", json={"discount": 14})
    msg = client.post("/api/publish").json()["detail"]["message"]
    vue = (Path(__file__).parents[1] / "web/src/components/PublishTab.vue").read_text()
    prefix = vue.split('id="publish-block"')[1].split("<strong>")[1].split("</strong>")[0]
    assert (prefix + " " + msg).count("Publish blocked") == 1
    assert msg[0].isupper()


def test_decision_table_scroll_box_shows_all_rows():
    from pathlib import Path
    import re

    css = (Path(__file__).parents[1] / "web/src/style.css").read_text()
    rule = re.search(r"^\.scroll \{([^}]*)\}", css, re.M).group(1)
    assert "max-height" not in rule
