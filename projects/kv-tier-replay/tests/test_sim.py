import pytest

from kvreplay import sim

SMALL = dict(sim.DEFAULTS, hbm_gb=1.0, dram_gb=0.0, nvme_gb=0.0)


def one(rows, **over):
    return sim.run(sim.parse_trace(rows), dict(SMALL, **over))


def test_second_turn_reuses_the_prefix():
    out = one("0,bot,a,0,2048\n10,bot,a,0,3072")
    assert out["requests"][1]["blocks"] == ["hbm"] * 4 + ["new"] * 2


def test_evicted_blocks_come_back_from_the_next_tier():
    rows = "0,bot,a,0,4096\n10,bot,b,0,4096\n20,bot,a,0,4096"
    assert one(rows, hbm_gb=0.7)["requests"][2]["blocks"] == ["new"] * 8
    assert one(rows, hbm_gb=0.7, dram_gb=10)["requests"][2]["blocks"].count("new") == 0


def test_prefix_is_cut_from_the_tail_first():
    out = one("0,bot,a,0,4096\n10,bot,a,0,4096", hbm_gb=0.7)
    assert out["requests"][1]["blocks"] == ["hbm"] * 4 + ["new"] * 4


def test_slow_disk_is_recomputed_instead_of_loaded():
    rows = "0,bot,a,0,4096\n10,bot,b,0,4096\n20,bot,a,0,4096"
    slow = dict(hbm_gb=0.7, nvme_gb=100, nvme_gbps=1.0)
    assert set(one(rows, **slow)["requests"][2]["blocks"]) == {"skipped"}
    always = one(rows, **slow, only_if_faster=False)
    assert always["requests"][2]["blocks"].count("nvme") > 0
    assert always["requests"][2]["ttft_s"] > one(rows, **slow)["requests"][2]["ttft_s"]


def test_more_tiers_never_cost_more_on_the_sample_day():
    rows = sim.compare(sim.sample_trace(), sim.DEFAULTS)["setups"]
    p95 = [r["p95_s"] for r in rows]
    assert p95 == sorted(p95, reverse=True) and p95[0] > 3 * p95[-1]


@pytest.mark.parametrize("rows,field", [("0,bot,a,0", "line 1"), ("0,bot,a,0,x", "prompt_tokens"), ("5,b,a,0,600\n1,b,a,0,600", "seconds"), ("0,b,a,900,600", "system_tokens"), ("nan,b,a,0,600", "seconds"), ("", "trace")])
def test_bad_trace_names_the_field(rows, field):
    with pytest.raises(sim.BadTrace, match=field):
        sim.parse_trace(rows)
