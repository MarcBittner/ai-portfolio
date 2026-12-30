import pytest
from fastapi.testclient import TestClient

from gpu_accept import api, checks

c = TestClient(api.app)
GOOD = "node=a gpus=8 nvlink=18 pcie=gen5x16 driver=570.1 cuda=12.8 nccl=372 nic=400 symerr=0 ecc=0 temp=70 read=45 dcgm=pass"


def run(results, **kw):
    r = c.post("/api/check", json={"results": results, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def held(results, **kw):
    return {f["check"] for n in run(results, **kw)["nodes"] for f in n["findings"]}


def test_good_node_passes():
    d = run(GOOD)
    assert d["verdict"] == "ACCEPT" and d["nodes"][0]["findings"] == []


@pytest.mark.parametrize(
    "old,new,check",
    [
        ("gpus=8", "gpus=7", "gpus"),
        ("nvlink=18", "nvlink=17", "nvlink"),
        ("gen5x16", "gen4x16", "pcie"),
        ("gen5x16", "gen5x8", "pcie"),
        ("nccl=372", "nccl=359", "nccl"),
        ("nic=400", "nic=200", "nic"),
        ("symerr=0", "symerr=3", "symerr"),
        ("ecc=0", "ecc=1", "ecc"),
        ("temp=70", "temp=81", "temp"),
        ("read=45", "read=39", "read"),
        ("dcgm=pass", "dcgm=fail", "dcgm"),
    ],
)
def test_each_fault_holds_the_node(old, new, check):
    assert held(GOOD.replace(old, new)) == {check}
    assert run(GOOD.replace(old, new))["verdict"] == "HOLD"


def test_limits_themselves_pass():
    assert held(GOOD.replace("nccl=372", "nccl=360").replace("temp=70", "temp=80").replace("read=45", "read=40")) == set()


def test_missing_measurement_is_not_a_pass():
    assert held(GOOD.replace(" ecc=0", "")) == {"ecc"}


def test_odd_software_version_is_found():
    d = run("\n".join([GOOD, GOOD.replace("node=a", "node=b"), GOOD.replace("node=a", "node=c").replace("570.1", "560.9")]))
    assert [n["node"] for n in d["nodes"] if n["findings"]] == ["c"]
    assert d["nodes"][2]["findings"][0]["check"] == "driver"


def test_two_versions_of_two_holds_both():
    d = run(GOOD + "\n" + GOOD.replace("node=a", "node=b").replace("cuda=12.8", "cuda=12.4"))
    assert all(n["findings"] for n in d["nodes"])


def test_roce_needs_mtu_and_pfc():
    assert held(GOOD, fabric="roce") == {"mtu", "pfc"}
    assert held(GOOD + " mtu=9000 pfc=on", fabric="roce") == set()


def test_b300_needs_800g():
    assert {"nic", "nccl", "pcie"} <= held(GOOD, platform="b300")


@pytest.mark.parametrize(
    "text,says",
    [
        ("", "no node lines"),
        ("gpus=8", "line 1: node"),
        (GOOD + "\n" + GOOD, "line 2: node"),
        (GOOD.replace("temp=70", "temp=hot"), "line 1: temp"),
        (GOOD.replace("temp=70", "temp=nan"), "line 1: temp"),
        (GOOD + " colour=red", "line 1: colour"),
        (GOOD + " ecc=0", "line 1: ecc"),
        (GOOD.replace("gen5x16", "fast"), "line 1: pcie"),
    ],
)
def test_wrong_input_names_line_and_field(text, says):
    r = c.post("/api/check", json={"results": text})
    assert r.status_code == 422 and says in r.json()["detail"]


def test_sample_and_report():
    d = run(checks.SAMPLE)
    assert d["verdict"] == "HOLD" and d["passed"] == 1 and len(d["nodes"]) == 4
    assert "made-up" in d["report"] and "gpu-03" in d["report"]
    assert "GPU node" in c.get("/").text
