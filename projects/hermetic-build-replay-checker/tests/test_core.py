import pytest
from fastapi.testclient import TestClient

from replaycheck import core, explain
from replaycheck.api import app

client = TestClient(app)


def test_clean_build_replays_identically():
    r = core.replay("clean")
    assert r["verdict"] == "REPLAYS IDENTICALLY"
    assert all(x["recorded"] == x["replayed"] for x in r["steps"])


@pytest.mark.parametrize("s", [s for s in core.SCENARIOS if s.id != "clean"])
def test_each_planted_defect_is_named(s):
    r = core.replay(s.id)
    assert r["causes"] == [s.expect]


def test_first_bad_action_and_downstream_marking():
    r = core.replay("timestamp")
    assert r["first_bad"] == "kernel.o"
    st = {x["action"]: x["status"] for x in r["steps"]}
    assert st["gmp_glue.o"] == "identical" and st["prover"] == "downstream"


def test_stale_cache_hit_is_not_trusted():
    r = core.replay("stalecache")
    k = next(x for x in r["steps"] if x["action"] == "kernel.o")
    assert k["source"] == "cache" and k["status"] == "stale" and "flint_config.h" in k["why"]
    assert r["verdict"] == "NOT REPRODUCIBLE"


def test_torn_write_costs_a_rebuild_not_the_run():
    r = core.replay("tornwrite")
    assert r["verdict"].startswith("REPLAYS IDENTICALLY")
    assert next(x for x in r["steps"] if x["action"] == "prover")["status"] == "rejected"


def test_toolchain_mismatch_is_refused_before_comparing():
    r = core.replay("toolchain")
    assert next(x for x in r["steps"] if x["action"] == "gmp_glue.o")["status"] == "refused"


def test_eval_all_pass():
    e = core.evaluate()
    assert e["passed"] == e["total"] == len(core.SCENARIOS)


def test_explain_rejects_invented_action(monkeypatch):
    rep = core.replay("timestamp")
    out = explain.explain(rep, True, True)
    assert out["source"] == "template" and "rejected" in out["note"]


def test_explain_accepts_checked_answer(monkeypatch):
    rep = core.replay("timestamp")
    reply = {"text": "kernel.o embeds the clock.", "tier": "t", "label": ""}
    monkeypatch.setattr(explain.llm, "chat", lambda *a, **k: reply)
    out = explain.explain(rep, True, False)
    assert out["source"] == "model"


def test_explain_rejects_wrong_cause(monkeypatch):
    rep = core.replay("timestamp")
    reply = {"text": "kernel.o has a stale_cache problem.", "tier": "t", "label": ""}
    monkeypatch.setattr(explain.llm, "chat", lambda *a, **k: reply)
    assert explain.explain(rep, True, False)["source"] == "template"


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/scenarios").json()) == len(core.SCENARIOS)
    assert client.get("/api/replay/nope").status_code == 404
    assert client.get("/api/replay/linkorder").json()["causes"] == ["listing"]
    assert client.post("/api/explain", json={"scenario": "clean"}).json()["source"] == "template"
    assert "Hermetic" in client.get("/").text
