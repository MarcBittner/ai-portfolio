import pytest

from gpu_incident.analyse import analyse, busbw
from gpu_incident.fixtures import KINDS, build


def top(kind, seed=0):
    return analyse(build(kind, seed))["findings"][0]


def test_xid79_localised_with_exact_numbers():
    inc = build("xid79", 0)
    f = top("xid79")
    assert (f["node"], f["component"], f["attribution"]) == ("n02", "gpu5", "provider")
    assert f["numbers"] == {"xid": 79, "pci_rev": "ff", "nvidia_smi_readable": False}
    assert analyse(inc)["busbw"]["deficit_pct"] == 61.5
    assert any("fallen off the bus" in e for e in f["evidence"])


def test_ecc_counts_come_from_smi_and_xids():
    f = top("ecc")
    assert f["cause"] == "gpu_ecc_failure"
    assert f["numbers"] == {"xids": [48, 64], "ecc_uncorrectable": 3, "remap_failures": 1, "ecc_corrected": 81}


def test_ib_flap_rate_math():
    f = top("ib_flap")
    assert (f["node"], f["component"]) == ("n05", "mlx5_2")
    assert f["numbers"]["link_downed"] == 19
    assert f["numbers"]["symbol_errors_per_hour"] == round(87227 / 24)
    assert f["numbers"]["rate_gbps"] == 100


def test_thermal_is_per_node_and_counts_gpus():
    f = top("thermal")
    assert f["node"] == "n07" and f["numbers"]["hot_gpus"] == 4
    assert f["numbers"]["clock_drop_pct"] == round(100 * (1 - 1252 / 1980), 1)


def test_placement_is_ours_and_only_when_no_hardware_cause():
    f = top("placement")
    assert f["attribution"] == "ours" and f["numbers"]["leaf_split"] == "3+1"


def test_env_is_customer():
    f = top("env")
    assert f["attribution"] == "customer" and f["numbers"]["ib_disabled_by_env"] is True
    assert "NCCL_IB_DISABLE=1" in f["evidence"][0]


def test_healthy_run_has_no_findings_despite_benign_corrected_ecc():
    a = analyse(build("healthy", 0))
    assert a["findings"] == [] and a["verdict"]["fault_found"] is False
    assert "9" in build("healthy", 0).smi_csv


@pytest.mark.parametrize("kind", KINDS)
def test_busbw_parses_expected_header(kind):
    assert busbw(build(kind, 3))["expected_gbps"] == 360.0


def test_removing_the_evidence_removes_the_finding():
    inc = build("xid79", 1)
    inc.dmesg = {n: "" for n in inc.dmesg}
    assert analyse(inc)["findings"] == []


def test_hardware_fault_suppresses_placement_blame():
    inc = build("ecc", 2)
    assert [f["cause"] for f in analyse(inc)["findings"]] == ["gpu_ecc_failure"]
