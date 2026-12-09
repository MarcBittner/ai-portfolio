import json

from readout import assistant


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Marketing incrementality readout" in client.get("/").text


def test_geotest_and_bad_scenario(client):
    r = client.get("/api/geotest", params={"scenario": "video"}).json()
    assert r["verdict"] in {"pays_back", "lift_unproven_payback"} and len(r["series"]["treated"]) == 18
    assert client.get("/api/geotest", params={"scenario": "x"}).status_code == 404


def test_readout_without_gateway_uses_labelled_template(client):
    r = client.post("/api/geotest/readout", json={"scenario": "brand_search"}).json()
    assert r["source"] == "template" and r["note"] == "no gateway configured" and r["text"]


def test_design_without_gateway_uses_rules_and_power(client):
    r = client.post("/api/design", json={"question": "Did our podcast sponsorship drive signups?"}).json()
    assert r["method"] == "geo_holdout" and r["source"] == "rules" and len(r["power"]) == 6
    b = client.post("/api/design", json={"question": "We ran a promo last month, did it work?"}).json()
    assert b["method"] == "before_after" and b["caveat"]


def test_visitor_limit(client):
    for _ in range(12):
        client.post("/api/mmm/readout")
    assert client.post("/api/mmm/readout").status_code == 429


def _fake(monkeypatch, text, tier="fallback"):
    monkeypatch.setattr(assistant, "chat", lambda *a, **k: {"ok": True, "text": text, "tier": tier, "label": "small", "why": ""})


def test_model_readout_accepted_only_when_numbers_check_out(client, monkeypatch):
    res = client.get("/api/geotest", params={"scenario": "video"}).json()
    _fake(monkeypatch, f"Return was {res['iroas']:.2f} per $1.")
    ok = client.post("/api/geotest/readout", json={"scenario": "video"}).json()
    assert ok["source"] == "model" and ok["tier"] == "fallback"
    _fake(monkeypatch, "Return was 9.87 per $1.")
    bad = client.post("/api/geotest/readout", json={"scenario": "video"}).json()
    assert bad["source"] == "template" and bad["rejected_numbers"] == [9.87]


def test_design_model_pick_validated(client, monkeypatch):
    _fake(monkeypatch, "mmm")
    assert client.post("/api/design", json={"question": "Did our podcast drive signups?"}).json()["source"] == "model"
    _fake(monkeypatch, "maybe geo_holdout or mmm")
    r = client.post("/api/design", json={"question": "Did our podcast drive signups?"}).json()
    assert r["source"] == "rules" and r["method"] == "geo_holdout"


def test_eval_passes(client):
    assert client.get("/api/eval").json()["passed"] is True
    json.dumps(client.get("/api/mmm").json())


def test_readout_advising_more_spend_against_the_verdict_is_rejected(client, monkeypatch):
    draft = ("The revenue lift in streaming video test regions was 3.9% compared to held-out regions. There's a 0.007 "
             "chance of this lift occurring by random chance. To proceed, allocate more resources to this ad platform "
             "to achieve the expected extra revenue of $589,496 with a return of 1.64.")
    monkeypatch.setattr(assistant, "chat", lambda *a, **k: {"ok": True, "text": draft, "tier": "fallback",
                                                            "label": "small", "why": ""})
    assert client.get("/api/geotest?scenario=video").json()["verdict"] == "lift_unproven_payback"
    out = client.post("/api/geotest/readout", json={"scenario": "video"}).json()
    assert out["source"] == "template" and out["rejected_draft"] == draft
    assert out["rejected_reason"] == "contradicts the finding"
    assert "range includes returns below break-even" in out["text"]
