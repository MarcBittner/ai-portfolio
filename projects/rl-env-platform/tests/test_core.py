import pytest
from fastapi.testclient import TestClient

from rl_env_platform import analysis, summarise
from rl_env_platform.cli import main as cli_main
from rl_env_platform.envs import DOMAINS, GridEnv
from rl_env_platform.jobs import Platform, resolve_config
from rl_env_platform.trainer import PRESETS, run_experiment


@pytest.fixture(scope="module")
def plat():
    p = Platform()
    p.preload()
    return p


def runs(p):
    return {(r["domain"], r["preset"]): p.reg.get_run(r["id"]) for r in p.reg.list_runs()}


def test_every_grid_layout_is_solvable():
    for sl in GridEnv.LAYOUTS:
        for seed in range(3):
            e = GridEnv(sl, seed)
            seen, todo = {e.start}, [e.start]
            while todo:
                x, y = todo.pop()
                for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                    n = (x + dx, y + dy)
                    ok = 0 <= n[0] < 6 and 0 <= n[1] < 6 and n not in e.walls and n not in e.lava
                    if ok and n not in seen:
                        seen.add(n)
                        todo.append(n)
            assert GridEnv.GOAL in seen, (sl, seed)


def test_training_is_deterministic():
    cfg = PRESETS["gridworld"]["baseline"]
    assert run_experiment("gridworld", cfg, 3) == run_experiment("gridworld", cfg, 3)


def test_preloaded_runs_and_reproduce(plat):
    r = runs(plat)
    assert r[("gridworld", "tuned")]["overall"]["success"] == 1.0
    assert plat.reproduce(r[("gridworld", "regressed")]["id"])["match"]


def test_compare_and_gate_name_the_slice(plat):
    r = runs(plat)
    g = analysis.gate(r[("gridworld", "tuned")], r[("gridworld", "regressed")])
    assert not g["pass"] and "lava" in g["failing"]
    assert analysis.gate(r[("gridworld", "baseline")], r[("gridworld", "tuned")])["pass"]


def test_compare_rejects_cross_domain(plat):
    r = runs(plat)
    with pytest.raises(ValueError):
        analysis.compare(r[("gridworld", "tuned")], r[("ticket-triage", "baseline")])


def test_dedupe_retry_and_force(plat):
    n = len(plat.reg.list_runs())
    j1 = plat.submit({"domain": "gridworld", "preset": "tuned", "seed": 7})
    plat.drain()
    job = plat.reg.get_job(j1)
    assert job["state"] == "succeeded" and any("deduplicated" in line for line in job["log"])
    assert len(plat.reg.list_runs()) == n
    j2 = plat.submit({"domain": "ticket-triage", "preset": "baseline", "seed": 21,
                      "inject_failure": True})
    plat.drain()
    job = plat.reg.get_job(j2)
    assert job["state"] == "succeeded" and job["attempts"] == 2
    assert len(plat.reg.list_runs()) == n + 1


def test_bad_specs_rejected(plat):
    for spec in ({"domain": "nope", "preset": "x"}, {"domain": "gridworld", "preset": "nope"},
                 {"domain": "gridworld", "preset": "tuned", "episodes": 10**6}):
        with pytest.raises(ValueError):
            plat.submit(spec)
    assert resolve_config({"domain": "gridworld", "preset": "tuned", "episodes": 50})["episodes"] == 50


def test_new_domain_plugs_in_by_registry_entry():
    assert set(DOMAINS) == set(PRESETS)



def _cmp(plat):
    r = runs(plat)
    return analysis.compare(r[("gridworld", "tuned")], r[("gridworld", "regressed")])


def test_number_check_accepts_registry_numbers_and_rejects_invented(plat):
    c = _cmp(plat)
    assert summarise.unsupported_numbers("Slice lava fell from 1.0 to 0.0; success is 0.75.", c) == []
    assert summarise.unsupported_numbers("Lava success fell by 42 points in run-0003.", c) == ["42"]


def test_summary_uses_model_when_numbers_check_out(plat):
    c = _cmp(plat)
    ok = summarise.summarise(c, chat=lambda *a: ("Lava success fell from 1.0 to 0.0.", "fallback", "small model"))
    assert ok["source"] == "model" and ok["tier"] == "fallback"
    bad = summarise.summarise(c, chat=lambda *a: ("Lava success fell to 12.5.", "fallback", "x"))
    assert bad["source"] == "template" and bad["rejected"] == ["12.5"]


def test_summary_falls_back_when_gateway_down(plat):
    def boom(*a):
        raise OSError("down")
    out = summarise.summarise(_cmp(plat), chat=boom)
    assert out["source"] == "template" and "unreachable" in out["label"]


def test_cli_exit_codes():
    assert cli_main(["gate", "--reference", "tuned", "--candidate", "regressed"]) == 1
    assert cli_main(["gate", "--reference", "baseline", "--candidate", "tuned"]) == 0


def test_api_flow(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "")
    from rl_env_platform.api import app
    with TestClient(app) as c:
        assert c.get("/health").json()["ok"]
        ids = {(r["domain"], r["preset"]): r["id"] for r in c.get("/api/runs").json()}
        a, b = ids[("gridworld", "tuned")], ids[("gridworld", "regressed")]
        g = c.get("/api/gate", params={"reference": a, "candidate": b}).json()
        assert g["pass"] is False and "lava" in g["failing"]
        s = c.post("/api/summarise", json={"a": a, "b": b}).json()
        assert s["source"] == "template"
        assert c.get("/api/compare", params={"a": a, "b": ids[("ticket-triage", "baseline")]}).status_code == 422
        assert c.get("/api/runs/run-9999").status_code == 404
        assert c.post("/api/jobs", json={"domain": "gridworld", "preset": "zzz"}).status_code == 422
        assert "rlenv_runs" in c.get("/metrics").text
        assert "RL environment run registry" in c.get("/").text


def test_busy_gateway_is_labelled_from_its_own_message(plat, monkeypatch):
    import io
    import urllib.error

    monkeypatch.setattr(summarise, "RETRY_BUSY_SECONDS", 0)
    calls = []

    def busy(*a):
        calls.append(1)
        raise urllib.error.HTTPError(
            "u", 429, "busy", {}, io.BytesIO(b'{"error":{"message":"small fallback model is busy","limit":"busy"}}'))

    out = summarise.summarise(_cmp(plat), chat=busy)
    assert len(calls) == 2 and out["source"] == "template" and "is busy" in out["label"]
