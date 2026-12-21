from fastapi.testclient import TestClient

from turnlab import codec
from turnlab.api import app
from turnlab.calls import CLASSES, build, corpus
from turnlab.turn_taking import PRESETS, Config, evaluate, gate, run_call

CALLS = corpus()


def test_baseline_cuts_in_on_mid_sentence_pause():
    ev = evaluate(CALLS, PRESETS["baseline"])
    assert ev["classes"]["mid_sentence_pause"]["accuracy"] < 0.3
    assert not gate(ev)["ship"]


def test_tuned_ships_and_semantic_wait_is_the_cause():
    assert gate(evaluate(CALLS, PRESETS["tuned"]))["ship"]
    no_sem = Config(**{**PRESETS["tuned"].to_dict(), "semantic": False})
    assert evaluate(CALLS, no_sem)["classes"]["trailing_filler"]["accuracy"] < 0.5


def test_short_barge_in_window_stops_on_backchannel():
    ev = evaluate(CALLS, PRESETS["eager"])
    assert ev["summary"]["false_stop_rate"] > 0.05
    assert "false_stop_rate" in [c["metric"] for c in gate(ev)["checks"] if not c["pass"]]


def test_real_barge_in_stops_after_onset():
    r = run_call(build("real_barge_in", 1), PRESETS["tuned"])
    assert r["agent_stopped"] and r["stop_latency_ms"] > 0


def test_deterministic():
    assert run_call(build("clean_turn", 4), PRESETS["tuned"]) == run_call(build("clean_turn", 4), PRESETS["tuned"])


def test_codec_more_stages_more_bits_less_error():
    a, b = codec.encode(2, 80), codec.encode(6, 80)
    assert b["bitrate_bps"] > a["bitrate_bps"] and b["snr_db"] > a["snr_db"]


def test_api_paths():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert set(c.get("/api/meta").json()["classes"]) == set(CLASSES)
    r = c.post("/api/run", json={"klass": "backchannel", "preset": "eager", "seed": 2}).json()
    assert r["result"]["klass"] == "backchannel"
    assert c.post("/api/run", json={"klass": "nope"}).status_code == 422
    assert c.post("/api/eval", json={"preset": "tuned"}).json()["gate"]["ship"] is True
    assert c.post("/api/eval", json={"preset": "x"}).status_code == 422
    assert c.get("/api/codec?stages=3&chunk_ms=100").json()["stages"] == 3
