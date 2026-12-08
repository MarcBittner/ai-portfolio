import yaml

from ipd import nodes
from ipd.samples import HOSTS

H = {h["id"]: h["text"] for h in HOSTS}


def test_healthy_hosts_admitted_with_vendor_resource():
    for hid, res in (("A", "nvidia.com/gpu"), ("D", "habana.ai/gaudi")):
        r = nodes.admit(H[hid])
        assert r["verdict"] == "admit" and not r["blockers"]
        docs = list(yaml.safe_load_all(r["manifest"]))
        assert docs[0]["spec"]["taints"][0]["key"] == res and docs[0]["metadata"]["labels"]["platform/gpu-count"] == "8"


def test_old_amd_stack_blocked_without_manifest():
    r = nodes.admit(H["B"])
    assert r["verdict"] == "fix_first" and r["manifest"] == ""
    assert set(r["blockers"]) == {"driver_version", "iommu", "cgroup_v2"}


def test_memory_errors_disk_and_network_block_but_ntp_only_warns():
    r = nodes.admit(H["C"])
    assert {"gpu_ecc", "disk_free", "network"} <= set(r["blockers"])
    assert r["warnings"] == ["clock_sync"]


def test_unknown_vendor_stops_early():
    r = nodes.admit("hostname: x\nvendor: tpu\ngpu_count: 1")
    assert r["blockers"] == ["known_vendor"]
