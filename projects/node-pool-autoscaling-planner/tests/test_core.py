from pathlib import Path

import pytest

from nodeplan.cli import main
from nodeplan.plan import review
from nodeplan.sim import Pool, pack, parse

DIR = Path(__file__).parents[1] / "src" / "nodeplan" / "scenarios"


def load(name):
    return parse((DIR / f"{name}.yaml").read_text())


def codes(rev):
    return {f["id"] for f in rev["findings"]}


def test_evening_peak_findings_and_plan_clears_pending_pods():
    rev = review(load("evening-peak"))
    assert codes(rev) >= {"OVERSIZED_REQUEST:search-api", "PDB_BLOCKS_DRAIN:search-api", "MAX_TOO_LOW:memory", "SLOW_SCALE_UP:general"}
    assert rev["before"]["pending_pod_minutes"] > 0
    assert rev["after"]["pending_pod_minutes"] == 0
    assert rev["after"]["cost_usd_day"] < rev["before"]["cost_usd_day"]


def test_critical_workload_leaves_spot():
    rev = review(load("spot-savings"))
    assert codes(rev) == {"CRITICAL_ON_SPOT:payments-api"}
    assert rev["after"]["pending_pod_minutes"] == 0


def test_healthy_cluster_is_left_alone():
    rev = review(load("healthy"))
    assert rev["findings"] == [] and rev["changes"] == []


def test_review_does_not_mutate_input():
    c = load("evening-peak")
    before = c.model_dump()
    review(c)
    assert c.model_dump() == before


def test_pack_respects_node_limit():
    pool = Pool(name="p", vcpu=8, mem_gb=32, hourly_usd=1, min=0, max=10)
    assert pack(pool, [(4, 4)] * 5, 10) == (5, 0)
    assert pack(pool, [(3.5, 4)] * 4, 10) == (2, 0)
    assert pack(pool, [(3.5, 4)] * 4, 1) == (1, 2)


@pytest.mark.parametrize("text", ["[]", "title: x\npools: []\nworkloads: []"])
def test_bad_documents_are_rejected(text):
    with pytest.raises(ValueError):
        parse(text)


def test_cli_exit_codes(capsys):
    assert main([str(DIR / "healthy.yaml")]) == 0
    assert main([str(DIR / "evening-peak.yaml")]) == 1
    assert main(["/nonexistent"]) == 2
    assert "pod-minutes" in capsys.readouterr().out
