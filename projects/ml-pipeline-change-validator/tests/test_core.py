import pytest

from mlpipe import gate, llm, pipeline
from mlpipe import scenarios as sc


@pytest.fixture(autouse=True)
def fresh_cache():
    pipeline.CACHE.clear()


def go(name, fail_at=None):
    return pipeline.run(sc.config(name), fail_at)


def test_baseline_is_reproducible():
    a = go("baseline")
    pipeline.CACHE.clear()
    b = go("baseline")
    assert a["metrics"] == b["metrics"] and a["model_hash"] == b["model_hash"]
    assert a["metrics"]["all"]["auc"] > 0.9


def test_second_run_is_all_cached():
    go("baseline")
    assert [s["status"] for s in go("baseline")["log"]] == ["cached"] * 3


def test_failure_then_resume_reuses_upstream():
    r = go("killed", "train")
    assert not r["ok"] and [s["status"] for s in r["log"]] == ["ran", "failed"]
    r2 = go("killed")
    assert [s["status"] for s in r2["log"]] == ["cached", "ran", "ran"]


def test_hash_changes_only_downstream():
    a, b = go("baseline"), go("precision")
    assert a["log"][0]["hash"] == b["log"][0]["hash"]
    assert a["log"][1]["hash"] != b["log"][1]["hash"]


def test_float32_passes_gate():
    base = go("baseline")["metrics"]
    assert gate.compare(base, go("precision")["metrics"])["verdict"] == "ACCEPT"


def test_zero_fill_is_rejected():
    base = go("baseline")["metrics"]
    g = gate.compare(base, go("impute_zero")["metrics"])
    assert g["verdict"] == "REJECT" and any("AUC" in r for r in g["reasons"])


def test_dropping_rows_shifts_cohort():
    base = go("baseline")["metrics"]
    g = gate.compare(base, go("impute_drop")["metrics"])
    assert g["verdict"] == "REJECT" and any("over 55" in r for r in g["reasons"])


def test_high_lr_diverges():
    r = go("lr_high")
    assert not r["ok"] and "diverged" in r["log"][-1]["why"]


def test_check_note():
    facts = "REJECT. AUC fell 0.191 (limit 0.01)"
    assert llm.check_note("REJECT: AUC fell 0.191.", facts, "REJECT") == []
    assert llm.check_note("REJECT: AUC fell 0.5.", facts, "REJECT")
    assert llm.check_note("ACCEPT, fine.", facts, "REJECT")
    assert llm.check_note("REJECT but safe to ship.", facts, "REJECT")
