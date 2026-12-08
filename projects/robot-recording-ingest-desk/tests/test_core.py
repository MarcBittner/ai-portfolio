import pytest

from ingestdesk import analyze, evaluate, llm, plan
from ingestdesk import profile as P
from ingestdesk.data import bundle


@pytest.fixture(scope="module")
def result():
    return analyze.analyze(bundle(), {}, use_model=False)


def kinds(result, name):
    return [f["kind"] for p in result["profiles"] if p["name"] == name for f in p["findings"]]


def test_planted_faults_found_exactly(result):
    assert sorted(kinds(result, "arm_joints.csv")) == ["gap", "missing_values"]
    assert sorted(kinds(result, "imu.jsonl")) == ["out_of_order", "spike"]
    assert sorted(kinds(result, "camera_index.csv")) == ["duplicate_time", "unit_mismatch"]
    assert kinds(result, "lidar_scans.json") == ["ragged_array"]
    assert kinds(result, "wheel_odom.csv") == ["no_anchor"]


def test_units_and_rates(result):
    t = {p["name"]: p["time"] for p in result["profiles"]}
    assert (t["arm_joints.csv"]["unit"], t["arm_joints.csv"]["rate_hz"]) == ("ms", 100.0)
    assert (t["imu.jsonl"]["unit"], t["imu.jsonl"]["rate_hz"]) == ("ns", 200.0)
    assert t["camera_index.csv"]["unit"] == "s"
    assert t["lidar_scans.json"]["unit"] == "iso8601" and t["lidar_scans.json"]["rate_hz"] == 10.0
    assert t["wheel_odom.csv"]["kind"] == "relative"


def test_dry_run_counts(result):
    d = {r["stream"]: r for r in result["dry_run"]}
    assert d["arm_joints.csv"]["skipped_blank"] == 5 and d["imu.jsonl"]["reordered"] == 3
    assert d["camera_index.csv"]["dropped_duplicates"] == 2 and d["lidar_scans.json"]["short_arrays_dropped"] == 3
    assert d["wheel_odom.csv"]["status"].startswith("blocked") and d["wheel_odom.csv"]["logged"] == 0
    assert all(r["status"] == "ok" or r["status"].startswith("blocked") for r in d.values())


def test_anchor_unblocks_and_is_labelled():
    r = analyze.analyze(bundle(), {"wheel_odom.csv": "arm_joints.csv"}, use_model=False)
    s = next(x for x in r["plan"]["streams"] if x["name"] == "wheel_odom.csv")
    assert not s["blocked"] and s["note"].startswith("ASSUMED")
    assert next(d for d in r["dry_run"] if d["stream"] == "wheel_odom.csv")["logged"] == 1200


def test_script_parses_and_paths_are_sanitised():
    files = {"evil.csv": "t_ms,a b'); import os #\n1700000000000,1\n1700000000010,2\n1700000000020,3\n"}
    r = analyze.analyze(files, {}, use_model=False)
    compile(r["script"], "s", "exec")
    assert "import os" not in [line.strip() for line in r["script"].splitlines()]


def test_pending_semantic_is_only_the_unruled_column(result):
    assert list(result["pending_semantics"]) == ["arm_joints.csv:wrench_fz"]
    assert plan.rule_semantic("accel.x") == "acceleration" and plan.rule_semantic("wrench_fz") is None and plan.rule_semantic("batt_v") is None


def test_bad_input_is_rejected():
    for name, text in [("a.txt", "x"), ("a.csv", ""), ("a.json", "{}"), ("a.json", "nope")]:
        with pytest.raises(P.ParseError):
            P.parse(name, text)
    with pytest.raises(P.ParseError):
        analyze.analyze({}, {}, use_model=False)


def test_no_time_column_blocks():
    r = analyze.analyze({"a.csv": "foo,bar\n1,2\n3,4\n"}, {}, use_model=False)
    assert r["plan"]["streams"][0]["blocked"] == "no timestamp column"


def test_model_answers_are_validated():
    assert llm.one_semantic("Force.") == "force" and llm.one_semantic("banana") is None and llm.one_semantic("") is None
    d = "stamp_ms: column name says ms"
    assert llm.valid_question("Is stamp_ms really in seconds?", "camera_index.csv", d)
    assert not llm.valid_question("Is this right?", "camera_index.csv", d)
    assert not llm.valid_question("Tell me about camera_index.csv.", "camera_index.csv", d)
    assert not llm.valid_question("camera_index.csv?\nsecond line?", "camera_index.csv", d)


def test_eval_gate_passes_offline_and_misses_the_hard_case():
    out = evaluate.run()
    assert out["gate"] and out["per_anomaly_case"]["small_gap_missed"]["got"] == []
    assert out["metrics"]["unit_accuracy"] >= 0.9


def test_prewarm_lines_cover_the_guided_path():
    from ingestdesk import prewarm
    lines = prewarm.lines()
    assert 2 <= len(lines) <= 4 and all(rec["temperature"] == 0 for rec in lines)
