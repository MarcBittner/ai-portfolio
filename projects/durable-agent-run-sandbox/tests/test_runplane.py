import os
import time

import pytest
from fastapi.testclient import TestClient

from runplane import agents, evals, manifest, sandbox, scheduler
from runplane.store import Store
from runplane.worker import work_one

KERNEL = sandbox.run("pass")["layers"] == {"landlock": "enforced", "seccomp": "enforced"}


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setenv("RUNPLANE_DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("DATABASE_URL", raising=False)


def test_eval_gate_passes():
    report = evals.evaluate()
    assert report["gate"] == "pass", report


@pytest.mark.parametrize("kind", list(agents.KINDS))
def test_each_agent_completes_with_one_effect_and_spans(kind):
    store = Store()
    run_id = store.enqueue("acme", kind, {})
    assert work_one(store, "pod-a")
    run = store.run(run_id)
    assert run["state"] == "succeeded", run["result"]
    assert len(run["effects"]) == 1
    assert any(s["name"].startswith(("invoke_agent", "agent run")) for s in run["spans"]), run["spans"]


@pytest.mark.skipif(not KERNEL, reason="needs seccomp and Landlock")
@pytest.mark.parametrize("code", [
    "open('x', 'w').write('fill the disk')",
    "import signal, os; signal.pthread_kill(__import__('threading').get_ident(), 0)",
    "import resource, os; resource.prlimit(os.getppid(), resource.RLIMIT_CPU, (1, 1))",
])
def test_more_escapes_are_denied(code):
    assert sandbox.run(code, require=True)["verdict"] == "denied by kernel policy"


@pytest.mark.skipif(not KERNEL, reason="needs seccomp and Landlock")
def test_threads_still_work():
    code = "import threading\nt = threading.Thread(target=print, args=('hi',)); t.start(); t.join()"
    assert sandbox.run(code, require=True)["output"].strip() == "hi"


def test_fair_share_protects_the_quiet_tenant():
    fifo, fair = scheduler.simulate("fifo"), scheduler.simulate("fair")
    assert fair["quiet"] < fifo["quiet"]


def test_manifest_is_locked_down():
    job, policy = manifest.render("r1", "acme", "findings")
    spec = job["spec"]["template"]["spec"]
    assert spec["runtimeClassName"] == "gvisor" and spec["automountServiceAccountToken"] is False
    assert policy["spec"]["ingress"] == []


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="set TEST_DATABASE_URL for Postgres")
def test_postgres_store_runs_an_agent():
    store = Store(os.environ["TEST_DATABASE_URL"])
    run_id = store.enqueue("acme", "findings", {})
    while store.run(run_id)["state"] != "succeeded":
        assert work_one(store, "pod-pg")
    assert len(store.run(run_id)["effects"]) == 1


def test_api_run_with_real_workers_survives_sigkill(monkeypatch):
    from runplane import api
    monkeypatch.setenv("LEASE_SECONDS", "2")
    monkeypatch.setattr(api, "pool", api.Pool())
    with TestClient(api.app) as client:
        run_id = client.post("/api/runs", json={"kind": "sre-investigator", "kill": "effect"}).json()["id"]
        for _ in range(120):
            run = client.get(f"/api/runs/{run_id}").json()
            if run["state"] in ("succeeded", "failed"):
                break
            time.sleep(0.5)
        assert run["state"] == "succeeded" and run["attempts"] == 2 and len(run["effects"]) == 1, run
        assert any("not repeated" in e["text"] for e in run["events"])
