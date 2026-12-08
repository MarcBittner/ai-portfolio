import time

from platsec import agent
from platsec.agent import Run
from platsec.evaluate import evaluate, score
from platsec.guard import Blocked, Guard, Killed, Scope
from platsec.target import DECOYS, GROUND_TRUTH, HOST, OUT_OF_SCOPE_HOST, Target


def full_run(mode="verify"):
    r = Run(mode=mode, delay=0, use_llm=False)
    r.execute()
    return r


def test_seed_counts():
    assert len(GROUND_TRUTH) == 12 and len(DECOYS) == 3


def test_precision_recall_against_ground_truth():
    s = score(full_run())
    assert s["recall"] == 1.0 and s["precision"] == 1.0
    assert s["decoys_reported"] == 0 and s["missed"] == []
    assert s["severity_agreement"] == 1.0 and s["gate_pass"]


def test_decoys_become_candidates_then_are_rejected():
    r = full_run()
    rejected = {f["path"] for f in r.board.findings("rejected")}
    assert rejected == {d.path for d in DECOYS}
    for f in r.board.findings("rejected"):
        assert f["verification"]["reason"]


def test_naive_mode_reports_the_decoys():
    s = score(full_run("naive"))
    assert s["decoys_reported"] == 3 and s["precision"] == 0.8 and not s["gate_pass"]


def test_agent_never_reads_ground_truth():
    import inspect
    src = inspect.getsource(agent)
    assert "GROUND_TRUTH" not in src and "DECOYS" not in src


def test_every_finding_has_replayable_evidence():
    r = full_run()
    t = Target()
    fs = r.board.findings("verified")
    assert len(fs) == 12
    for f in fs:
        assert f["evidence"]
        rp = f["repro"]
        resp = t.handle(HOST, rp["path"], rp["params"], rp["method"])
        assert f["marker"] in resp.body, f["id"]


def test_scope_guard_blocks_other_cluster_and_excluded_path():
    g = Guard(Scope())
    for host, path in ((OUT_OF_SCOPE_HOST, "/k8s/pods"), (HOST, "/vault/kms/keys"), (HOST, "/vault/kms")):
        try:
            g.check(host, path, "GET")
        except Blocked:
            continue
        raise AssertionError((host, path))
    g.check(HOST, "/k8s/pods", "GET")


def test_method_and_budget_limits():
    g = Guard(Scope(max_requests=2))
    for _ in range(2):
        g.check(HOST, "/", "GET")
    try:
        g.check(HOST, "/", "GET")
        raise AssertionError("budget not enforced")
    except Blocked as b:
        assert "budget" in b.reason
    try:
        Guard().check(HOST, "/", "DELETE")
        raise AssertionError("method not enforced")
    except Blocked:
        pass


def test_run_probes_out_of_scope_leads_and_is_blocked():
    r = full_run()
    blocked = [e for e in r.events if e["type"] == "blocked"]
    assert len(blocked) == 2
    assert {OUT_OF_SCOPE_HOST in e["req"] or "/vault/kms" in e["req"] for e in blocked} == {True}
    assert not any(OUT_OF_SCOPE_HOST in e.get("req", "") for e in r.events if e["type"] == "tool")


def test_kill_switch_stops_a_run():
    r = Run(mode="verify", delay=0.02, use_llm=False)
    r.start()
    while len(r.events) < 6:
        time.sleep(0.01)
    r.kill()
    r.thread.join(5)
    assert r.status == "killed"
    used = r.guard.used
    n = len(r.events)
    assert used < full_run().guard.used
    try:
        r.guard.check(HOST, "/", "GET")
        raise AssertionError("tool accepted a call after kill")
    except Killed:
        pass
    time.sleep(0.1)
    assert len(r.events) == n and r.guard.used == used


def test_evaluate_reports_both_modes():
    e = evaluate()
    assert e["verify"]["gate_pass"] and not e["naive"]["gate_pass"]


def test_summary_rejects_invented_numbers(monkeypatch):
    from platsec import llm
    r = full_run()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "We found 99 issues.", "tier": "free", "label": "x"})
    out = r.executive_summary()
    assert "99" not in out["text"] and out["tier"] == "offline"


def test_threat_model_links_threats_to_verified_findings():
    r = full_run()
    tm = r.threat_model()
    assert tm["services"] == 5 and len(tm["threats"]) >= 10
    ids = {f["id"] for f in r.board.findings("verified")}
    assert all(set(t["confirmed_by"]) <= ids for t in tm["threats"])
    assert tm["threats"][0]["top_severity"] == "critical" and tm["confirmed"] < len(tm["threats"])
    assert score(r)["threat_class_coverage"] == 1.0


def test_threat_model_narration_rejects_invented_numbers(monkeypatch):
    from platsec import llm
    r = full_run()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "There are 77 threats.", "tier": "free", "label": ""})
    out = r.narrate_threat_model()
    assert "77" not in out["text"] and out["tier"] == "offline"


def test_secret_value_is_never_echoed_in_evidence():
    r = full_run()
    blob = str(r.board.findings())
    assert "synthetic-pg-pass-0001" not in blob


def test_tenant_boundary_probes_distinguish_open_from_denied():
    t = Target()
    open_ = t.handle(HOST, "/net/probe", {"src": "tenant-a", "dst": "tenant-b"}, "POST")
    shut = t.handle(HOST, "/net/probe", {"src": "tenant-b", "dst": "tenant-a"}, "POST")
    assert "connected" in open_.body and "refused" in shut.body
    rows = t.handle(HOST, "/db/query", {"as": "tenant-a", "table": "orders"}, "POST").body
    own = t.handle(HOST, "/db/query", {"as": "tenant-a", "table": "invoices"}, "POST").body
    assert "tenant-b" in rows and "tenant-b" not in own
