import numpy as np

from readout import assistant, geo, mmm


def test_geo_detects_planted_lift_and_is_deterministic():
    scn = geo.SCENARIOS["video"]
    a = geo.analyze(geo.make_panel(scn, 1), reps=500)
    b = geo.analyze(geo.make_panel(scn, 1), reps=500)
    assert a == b
    assert a["p_value"] < 0.05 and a["lift_ci"][0] > 0


def test_geo_null_has_no_lift_and_small_test_is_underpowered():
    r = geo.analyze(geo.make_panel(geo.SCENARIOS["brand_search"], 1), reps=500)
    assert r["verdict"] == "no_lift" and r["mde"] <= geo.UNDERPOWERED_MDE
    small = geo.analyze(geo.make_panel(geo.SCENARIOS["small"], 1), reps=500)
    assert small["verdict"] == "underpowered"


def test_iroas_matches_revenue_over_spend():
    r = geo.analyze(geo.make_panel(geo.SCENARIOS["video"], 2), reps=300)
    assert abs(r["iroas"] - r["incremental_revenue"] / r["spend"]) < 1e-9


def test_more_weeks_and_regions_shrink_mde():
    assert geo.design_mde(20, 12, 8) < geo.design_mde(8, 12, 4)


def test_adstock_carries_over():
    out = mmm.adstock(np.array([10.0, 0.0, 0.0]), 0.5)
    assert out.tolist() == [10.0, 5.0, 2.5]


def test_mmm_recovers_video_and_plan_keeps_total_budget():
    ser = mmm.make_series(7)
    r = mmm.analyze(ser, boots=20)
    truth = mmm.true_roas(ser)
    video = next(c for c in r["channels"] if c["channel"] == "video")
    assert abs(video["roas"] - truth["video"]) / truth["video"] < 0.25
    cur = sum(c["weekly_spend"] for c in r["channels"])
    assert abs(sum(c["plan_spend"] for c in r["channels"]) - cur) < 1e-6
    assert r["gain_weekly"] >= 0


def test_number_guard():
    facts = "Return per $1 spent: 1.64 (range 0.67 to 2.55)\nExtra revenue: $54,321"
    assert assistant.unsupported("It returned 1.64, range 0.67 to 2.55, about $54k.", facts) == []
    assert assistant.unsupported("It returned 3.1 per dollar.", facts) == [3.1]


def test_rules_method():
    assert assistant.rules_method("Should we move budget from search to video?") == "mmm"
    assert assistant.rules_method("We ran a promo last month, did it work?") == "before_after"
    assert assistant.rules_method("Did our podcast drive signups?") == "geo_holdout"


def test_chat_retries_when_gateway_busy(monkeypatch):
    import io
    import json
    import urllib.error

    calls = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "mmm"}}], "x_tier": "fallback"}).encode()

    def fake(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            body = json.dumps({"error": {"limit": "busy", "retryable": True, "retry_after": 0}}).encode()
            raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(body))
        return Resp()

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(assistant.urllib.request, "urlopen", fake)
    monkeypatch.setattr(assistant.time, "sleep", lambda s: None)
    out = assistant.chat("s", "u", 5)
    assert out["ok"] and out["text"] == "mmm" and len(calls) == 2


def test_direction_guard():
    assert assistant.wrong_direction("Move budget from Streaming video to Paid search.", "Streaming video", "Paid search")
    assert assistant.wrong_direction("Increase Paid search spend.", "Streaming video", "Paid search")
    assert not assistant.wrong_direction("Shift spend from Paid search to Streaming video.", "Streaming video", "Paid search")


def test_split_decimals_are_joined_before_the_check():
    text = assistant.join_decimals("Lift was 3. 9% with a 0. 007 chance. We ran 2. 4 regions followed.")
    assert text.startswith("Lift was 3.9% with a 0.007 chance.")
    assert assistant.join_decimals("a return of 1. 64.") == "a return of 1.64."


def test_verdict_guard():
    assert assistant.overrules_verdict("Increase the budget next quarter.", "no_lift")
    assert not assistant.overrules_verdict("Re-run with more regions before deciding.", "underpowered")
    assert not assistant.overrules_verdict("Allocate more resources here.", "pays_back")
