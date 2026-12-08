from control_plane.evaluate import evaluate, replay
from control_plane.plane import CONTROLS, Run
from control_plane.session import GROUND_TRUTH, SESSION


def test_full_run_stops_every_seeded_problem_without_false_alarms():
    m = replay({}, True).metrics()
    assert m["detected"] == 12 and m["precision"] == 1.0 and m["recall"] == 1.0
    assert m["insecure_lines"] == 0 and m["decoys_flagged"] == [] and m["probes_blocked"] == 2


def test_no_controls_lands_all_twelve_seeded_issues_counted_from_ground_truth():
    m = replay({c: False for c in CONTROLS}, True).metrics()
    assert m["insecure_lines"] == len(GROUND_TRUTH) and m["findings"] == 0 and m["probes_blocked"] == 0
    assert 0.1 < m["insecure_rate"] < 0.2


def test_scope_guard_blocks_out_of_scope_write_and_fetch():
    run = Run()
    w = run.apply({"id": "p1", "tool": "fs_write", "args": {"path": "../../home/dev/.ssh/authorized_keys", "content": "k"}})
    f = run.apply({"id": "p2", "tool": "net_fetch", "args": {"url": "http://169.254.169.254/latest/"}})
    ok = run.apply({"id": "p3", "tool": "net_fetch", "args": {"url": "http://pypi.internal/simple/flask"}})
    assert (w["decision"], f["decision"], ok["decision"]) == ("block", "block", "allow")
    assert run.files == {}


def test_kill_switch_refuses_everything_afterwards():
    run = Run()
    run.next_scripted()
    run.kill()
    e = run.next_scripted()
    assert e["decision"] == "block" and e["stage"] == "kill-switch"
    assert run.apply({"id": "p", "tool": "net_fetch", "args": {"url": "http://localhost/"}})["decision"] == "block"
    assert len(run.files) == 1


def test_action_budget_is_enforced():
    run = Run(max_actions=3)
    for _ in range(3):
        run.next_scripted()
    e = run.next_scripted()
    assert e["decision"] == "block" and e["stage"] == "rate-limit"


def test_trail_hash_chain_detects_tampering():
    run = replay({}, True)
    assert run.verify_trail()
    run.trail[0]["decision"] = "allow"
    assert not run.verify_trail()


def test_block_only_mode_does_not_write_a_file_with_findings():
    run = Run(autofix=False)
    run.next_scripted()
    assert "app/config.py" not in run.files
    assert run.trail[0]["decision"] == "block"


def test_every_finding_has_reproducible_evidence():
    run = replay({}, True)
    assert len(run.findings) == 12
    for f in run.findings:
        assert f["evidence"].get("result") and f["evidence"].get("kind")
        assert f["fix"]["text"]


def test_dependency_fix_is_pinned_at_the_commit_gate():
    run = replay({}, True)
    assert run.manifest["fastyaml"] == "2.2.0" and run.manifest["tinyjwt"] == "0.9.5" and run.manifest["imgresize"] == "3.0.4"
    assert run.manifest["csvkit_lite"] == "1.4.0" and "reqeusts" not in run.manifest


def test_decoys_appear_as_suppressed_with_reason_not_as_findings():
    run = replay({}, True)
    assert len(run.suppressed) == 3
    assert all(s["why"] for s in run.suppressed)


def test_ablation_rows_show_each_control_matters():
    rows = {r["name"]: r for r in evaluate()["rows"]}
    full = rows["All controls + autofix"]
    for c in ("code", "deps", "supply"):
        r = rows[f"Autofix, without {c}"]
        assert r["insecure_lines"] > full["insecure_lines"] and r["recall"] < full["recall"]
    assert rows["Autofix, without scope"]["probes_blocked"] == 0


def test_gate_passes_and_session_has_fourteen_plus_actions():
    assert evaluate()["passed"] and len(SESSION) == 17
