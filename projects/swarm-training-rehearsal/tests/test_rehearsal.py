import asyncio
import random

import numpy as np
import pytest
from fastapi.testclient import TestClient

from swarm_rehearsal import vclock
from swarm_rehearsal.app import app
from swarm_rehearsal.net import Link, Meter, TransferFailed, tc_commands, transfer
from swarm_rehearsal.rehearsal import Run, Scenario
from swarm_rehearsal.store import ObjectStore, PreconditionFailed, load_latest, save_checkpoint

SMALL = Scenario(aws=1, gcp=1, azure=1, consumer=8, rounds=10, checkpoint_every=3)


def test_virtual_clock_skips_waiting():
    async def wait():
        await asyncio.sleep(3600)
        return asyncio.get_running_loop().time()

    assert vclock.run(wait()) >= 3600


def test_loss_and_latency_lower_usable_bandwidth():
    assert Link(100, 100, 100, 0).rate_mbps(True) == 100
    assert Link(100, 100, 100, 0.02).rate_mbps(True) < 20


def test_transfer_gives_up_on_a_dead_link():
    class AlwaysResets(random.Random):
        def random(self):
            return 0.0

    with pytest.raises(TransferFailed):
        vclock.run(transfer(Link(10, 10, 10, 0.5), 1, True, AlwaysResets(), Meter()))


def test_tc_commands_carry_the_link_numbers():
    text = tc_commands(Link(25, 100, 90, 0.01))
    assert "delay 90ms" in text and "loss 1%" in text and "rate 25mbit" in text


def test_corrupt_checkpoint_is_skipped():
    store = ObjectStore()
    save_checkpoint(store, 1, [np.ones(3)])
    newest = save_checkpoint(store, 2, [np.zeros(3)])
    store.objects[newest] = store.objects[newest][:-5]
    step, params, rejected = load_latest(store)
    assert (step, rejected) == (1, [2])
    assert params[0].tolist() == [1, 1, 1]


def test_conditional_put_refuses_a_stale_writer():
    store = ObjectStore()
    tag = store.put("k", b"a")
    store.put("k", b"b", if_match=tag)
    with pytest.raises(PreconditionFailed):
        store.put("k", b"c", if_match=tag)


def test_quorum_beats_waiting_for_all_under_churn():
    s = Scenario(churn_per_hour=4, rounds=15)
    strict = vclock.run(Run(s, "wait_for_all").execute())
    quorum = vclock.run(Run(s, "quorum").execute())
    assert quorum["finished"]
    assert strict["restarts"] > quorum["restarts"]
    assert quorum["hours"] < strict["hours"]


def test_crash_restores_and_redoes_rounds():
    result = vclock.run(Run(SMALL, "quorum").execute())
    assert result["finished"] and result["rounds_redone"] > 0
    assert any("Restored the checkpoint" in e["text"] for e in result["events"])


def test_restored_run_repeats_the_same_losses():
    result = vclock.run(Run(SMALL, "quorum").execute())
    seen = {}
    repeats = [(seen[step], loss) for _, loss, step in result["curve"] if seen.setdefault(step, loss) != loss]
    steps = [step for _, _, step in result["curve"]]
    assert len(steps) > len(set(steps))
    assert all(abs(a - b) < 0.2 for a, b in repeats)


def test_model_learns_and_runs_repeat_exactly():
    a = vclock.run(Run(SMALL, "quorum").execute())
    b = vclock.run(Run(SMALL, "quorum").execute())
    assert a == b
    assert a["curve"][-1][1] < a["curve"][0][1]


def test_api_stale_plan_is_refused_and_terraform_covers_three_clouds():
    client = TestClient(app)
    client.post("/api/fleet/reset", json={})
    wanted = {"aws": 4, "gcp": 2, "azure": 3}
    plan = client.post("/api/fleet/plan", json=wanted).json()
    assert client.post("/api/fleet/apply", json=plan).json()["state"]["nodes"] == wanted
    stale = client.post("/api/fleet/apply", json=plan)
    assert stale.status_code == 409 and "Plan again" in stale.json()["detail"]
    resources = client.post("/api/fleet/terraform", json=wanted).json()["resource"]
    assert resources["aws_instance"]["worker"]["count"] == 4
    assert resources["google_compute_instance"]["worker"]["count"] == 2
    assert resources["azurerm_linux_virtual_machine"]["worker"]["count"] == 3


def test_api_rehearsal_health_and_metrics():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    body = {"consumer": 6, "aws": 1, "gcp": 0, "azure": 0}
    results = client.post("/api/rehearse", json=body).json()["results"]
    assert set(results) == {"wait_for_all", "quorum"}
    assert "swarm_rehearsals_total" in client.get("/metrics").text
    assert client.post("/api/rehearse", json={"consumer": 500}).status_code == 422
