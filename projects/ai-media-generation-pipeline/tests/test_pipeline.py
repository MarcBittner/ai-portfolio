import pytest

from mediagen import providers as pv
from mediagen.service import Denied

SCENE = "Two riders race across the desert. A driver flees. The valley sits in fog."


async def run(rig, scene=SCENE, who="tok-a-editor"):
    store, pipe, svc = rig
    p = svc.principal(who)
    plan = await svc.make_plan(p, scene, "t", use_model=False)
    svc.approve(p, plan["id"], None)
    await pipe.drain()
    return p, plan


async def test_jobs_complete_and_charge_exactly_the_output_costs(rig):
    store, pipe, svc = rig
    p, _ = await run(rig)
    jobs = svc.jobs(p)
    assert jobs and all(j["status"] == "succeeded" for j in jobs)
    spent = store.one("SELECT spent_cents AS c FROM workspaces WHERE id='studio-a'")["c"]
    outs = store.one("SELECT SUM(cost_cents) AS c FROM outputs")["c"]
    assert spent == outs == sum(j["cost_cents"] for j in jobs)


async def test_video_down_falls_back_degraded_and_opens_breaker(rig):
    store, pipe, svc = rig
    pipe.specs["kinetic-video"].chaos = "down"
    p, _ = await run(rig)
    motion = [j for j in svc.jobs(p) if j["shot"]["kind"] == "motion"]
    assert motion and all(j["status"] == "succeeded" and j["degraded"] == 1 for j in motion)
    assert all(j["provider"] == "lumen-image" for j in motion)
    assert pipe.breakers["kinetic-video"].state in ("open", "half-open")
    assert any(e["kind"] == "skip" for j in motion for e in j["events"]) or pipe.metrics()["retries"] > 0


async def test_all_providers_down_fails_jobs_and_charges_nothing(rig):
    store, pipe, svc = rig
    for s in pipe.specs.values():
        s.chaos = "down"
    p, _ = await run(rig)
    assert all(j["status"] == "failed" for j in svc.jobs(p))
    assert store.one("SELECT spent_cents AS c FROM workspaces WHERE id='studio-a'")["c"] == 0


async def test_settle_is_idempotent(rig):
    store, pipe, svc = rig
    p, _ = await run(rig, "A detective opens the door.")
    j = svc.jobs(p)[0]
    out = {
        "id": j["output_id"],
        "version": 1,
        "provider": "x",
        "svg": "",
        "cost_cents": 99,
        "latency_ms": 1,
        "degraded": False,
    }
    before = store.one("SELECT spent_cents AS c FROM workspaces WHERE id='studio-a'")["c"]
    assert store.settle(j["id"], out) is False
    assert store.one("SELECT spent_cents AS c FROM workspaces WHERE id='studio-a'")["c"] == before


async def test_approve_twice_creates_no_duplicate_jobs(rig):
    store, pipe, svc = rig
    p, plan = await run(rig)
    n = len(svc.jobs(p))
    again = svc.approve(p, plan["id"], None)
    assert again["queued"] == [] and len(svc.jobs(p)) == n


async def test_regenerate_adds_version_and_revert_restores(rig):
    store, pipe, svc = rig
    p, _ = await run(rig, "A detective opens the door.")
    j = svc.jobs(p)[0]
    first = j["output_id"]
    svc.regenerate(p, j["id"])
    await pipe.drain()
    j2 = svc.job(p, j["id"])
    assert len(j2["versions"]) == 2 and j2["output_id"] != first
    svc.revert(p, j["id"], 1)
    assert svc.job(p, j["id"])["output_id"] == first
    acts = [a["action"] for a in svc.audit_log(p)]
    assert "job.regenerate" in acts and "job.reverted" in acts


async def test_cancel_queued_job(rig):
    store, pipe, svc = rig
    p = svc.principal("tok-a-editor")
    plan = await svc.make_plan(p, SCENE, "t", use_model=False)
    pipe.tasks[0].cancel()
    for t in pipe.tasks[1:]:
        t.cancel()
    q = svc.approve(p, plan["id"], None)["queued"]
    svc.cancel(p, q[0])
    assert svc.job(p, q[0])["status"] == "cancelled"
    with pytest.raises(Denied):
        svc.cancel(p, q[0])


async def test_budget_blocks_approval(rig):
    store, pipe, svc = rig
    p = svc.principal("tok-b-editor")
    plan = await svc.make_plan(p, SCENE, "t", use_model=False)
    with pytest.raises(Denied) as e:
        svc.approve(p, plan["id"], None)
    assert e.value.status == 402
    assert store.one("SELECT COUNT(*) AS c FROM jobs")["c"] == 0


def test_provider_behaviour_is_deterministic():
    spec = pv.PROVIDERS["kinetic-video"]
    a = [(pv.latency_ms(spec, f"job-{i:04d}", 1), pv.fault(spec, f"job-{i:04d}", 1)) for i in range(20)]
    b = [(pv.latency_ms(spec, f"job-{i:04d}", 1), pv.fault(spec, f"job-{i:04d}", 1)) for i in range(20)]
    assert a == b and any(f for _, f in a)


def test_render_marks_degraded_and_is_stable():
    shot = {"size": "wide", "camera": "pan", "seconds": 3, "description": "Skyline", "kind": "motion"}
    assert pv.render(shot, "lumen-image", True, "s") == pv.render(shot, "lumen-image", True, "s")
    assert "degraded" in pv.render(shot, "lumen-image", True, "s")
    assert "degraded" not in pv.render(shot, "lumen-image", False, "s")
