import itertools
import json
import re
import shutil

import pytest
from helpers import CASES, ROOT, SETUP, STATIC, browser_run, case_lines, node, run, value

WAITS = SETUP["waits_ms"]
needs_node = pytest.mark.skipif(not node(), reason="node is not installed")
COMPILER = shutil.which("g++")  # it ships the address checker; not every clang install does

# States and reasons as the flight software numbers them.
COMING_DOWN, SLOWING, HOLDING, SLOW_LANDING, ON_GROUND = range(5)


def test_the_count_is_fixed_at_64_faulted_and_32_good():
    kinds = [c["kind"] for c in CASES["cases"]]
    assert [kinds.count(k) for k in ("silent", "returns", "frozen", "late", "good")] == [16, 16, 16, 16, 32]
    shown = CASES["cases"][CASES["shown"]]
    assert (shown["kind"], shown["fault_height_mm"]) == ("silent", 4200)


def test_the_sum_by_hand_only_the_longest_wait_passes_the_height():
    speed, brake = value("aircraft", "descent_mm_s"), value("aircraft", "max_brake_mm_s2")
    braking_mm = speed * speed // (2 * brake)
    assert braking_mm == 2450
    needs = [braking_mm + speed * w // 1000 for w in WAITS]
    assert needs == [2660, 3150, 4200]
    assert [n > value("limits", "slow_at_mm") for n in needs] == [False, False, True]


def test_the_flight_part_takes_nothing_from_the_bench():
    source = (ROOT / "cpp/flight.cpp").read_text()
    assert re.findall(r'#include\s+[<"]([^>"]+)', source) == ["stdint.h", "can.h"]
    assert "bench" not in source.lower()


@needs_node
def test_the_compiled_flight_files_import_nothing():
    for path in sorted((STATIC / "builds").glob("wait-*.wasm")):
        script = (
            "const m=new WebAssembly.Module(require('fs').readFileSync(process.argv[1]));"
            "console.log(WebAssembly.Module.imports(m).length)"
        )
        assert run([node(), "-e", script, str(path)]).stdout.strip() == "0", path.name


@needs_node
@pytest.mark.skipif(not COMPILER, reason="no C++ compiler")
@pytest.mark.parametrize("wait", WAITS)
def test_native_with_checks_and_browser_files_agree_on_all_96(wait, tmp_path):
    built = run(["bash", "scripts/native.sh", COMPILER, str(wait), str(tmp_path / "harness")])
    assert built.returncode == 0, built.stderr
    first = run([str(tmp_path / "harness")], input=case_lines())
    second = run([str(tmp_path / "harness")], input=case_lines())
    assert first.returncode == 0, first.stderr
    assert "runtime error" not in first.stderr
    assert first.stdout == second.stdout
    native = [json.loads(line) for line in first.stdout.splitlines()]
    assert native == browser_run(wait)
    assert len(native) == 96


def shown(wait):
    return browser_run(wait)[CASES["shown"]]


@needs_node
def test_the_long_wait_lands_hard_and_the_middle_one_does_not():
    limit = value("judge", "hard_mm_s")
    assert shown(500)["touchdown_mm_s"] > limit
    assert shown(200)["touchdown_mm_s"] <= limit


@needs_node
@pytest.mark.parametrize("wait", WAITS)
def test_every_landing_ends_on_the_ground_and_the_safe_state_never_switches_back(wait):
    for result in browser_run(wait):
        states = [entry[2] for entry in result["log"]]
        assert states[-1] == ON_GROUND
        if SLOW_LANDING in states:
            assert set(states[states.index(SLOW_LANDING) :]) <= {SLOW_LANDING, ON_GROUND}


@needs_node
@pytest.mark.parametrize("wait", WAITS)
def test_a_returned_sensor_is_never_believed_in_the_last_stretch(wait):
    for result in browser_run(wait):
        for (_, reason, state, height), (_, _, before, _) in zip(result["log"][1:], result["log"]):
            if before == HOLDING and state == COMING_DOWN:
                assert height > value("limits", "last_stretch_mm"), (reason, height)


@needs_node
def test_frozen_and_late_messages_are_noticed_high_up_whatever_the_wait():
    for wait in WAITS:
        for case, result in zip(CASES["cases"], browser_run(wait)):
            if case["kind"] in ("frozen", "late") and case["fault_height_mm"] >= 7000:
                assert result["noticed"], (wait, case)


@needs_node
def test_damaged_repeated_and_old_messages_are_not_believed():
    result = run([node(), "tests/frames.mjs"])
    assert result.returncode == 0, result.stderr


@needs_node
@pytest.mark.parametrize("wait", WAITS)
def test_a_sensor_that_comes_back_high_up_is_trusted_again(wait):
    resumed = 0
    for case, result in zip(CASES["cases"], browser_run(wait)):
        states = [entry[2] for entry in result["log"]]
        resumed += case["kind"] == "returns" and (HOLDING, COMING_DOWN) in itertools.pairwise(states)
    assert resumed > 0


@needs_node
@pytest.mark.parametrize(("wait", "ready", "hard", "broken"), [(60, False, 0, 16), (200, True, 0, 0), (500, False, 2, 0)])
def test_the_rule_written_before_the_first_run_decides(wait, ready, hard, broken):
    """The figures are what the first complete run showed; the limits and landings did not change for them."""
    script = (
        "import('./src/silentsensor/static/sim.js').then(({judge})=>{const fs=require('fs');"
        "const read=(f)=>JSON.parse(fs.readFileSync('src/silentsensor/static/data/'+f));"
        "const results=JSON.parse(fs.readFileSync(0,'utf8'));"
        "console.log(JSON.stringify(judge(read('cases.json').cases,results,read('setup.json'))))})"
    )
    counts = json.loads(run([node(), "-e", script], input=json.dumps(browser_run(wait))).stdout)
    assert (counts["ready"], counts["hardFaulted"] + counts["hardGood"], counts["broken"]) == (ready, hard, broken)
