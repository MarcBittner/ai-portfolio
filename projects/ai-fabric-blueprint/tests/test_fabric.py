import itertools

import pytest
from fastapi.testclient import TestClient

from fabricplan import blueprint, bringup, topology
from fabricplan.api import app
from fabricplan.topology import PLATFORMS, Spec, size

client = TestClient(app)


@pytest.mark.parametrize(
    "gpus,platform,design,oversub",
    list(itertools.product([8, 256, 1000, 4096], PLATFORMS, ["rail", "fat-tree"], [1, 2, 3])),
)
def test_no_switch_is_overfilled_and_no_port_is_used_twice(gpus, platform, design, oversub):
    try:
        f = size(Spec(gpus, platform, design, oversub))
    except ValueError as exc:
        assert "three tiers" in str(exc)
        return
    _, links = blueprint.build(f.spec)
    used = set()
    for x in links:
        for end in ((x.a, x.a_port), (x.b, x.b_port)):
            assert end not in used, end
            used.add(end)
    for device, port in used:
        if not device.startswith("gpu-"):
            front = blueprint.FRONT_SPINE_RADIX if "spine" in device else blueprint.FRONT_LEAF_RADIX
            radix = front if device.startswith("fe-") else f.platform.radix
            assert int(port.split("/")[1]) <= radix, (device, port)
    backend = [x for x in links if x.fabric == "backend"]
    assert len(backend) == f.servers * 8 + topology.fabric_links(f)


def test_largest_site_sizes_on_every_platform_that_holds_it():
    for platform in PLATFORMS:
        f, links = blueprint.build(Spec(gpus=16384, platform=platform))
        assert f.servers == 2048
        ends = [end for x in links for end in ((x.a, x.a_port), (x.b, x.b_port))]
        assert len(ends) == len(set(ends))
        backend = [(d, q) for d, q in ends if d.startswith(("p", "core"))]
        assert max(int(q.split("/")[1]) for _, q in backend) <= f.platform.radix
        spine_ports = [x.b_port for x in links if x.b.startswith("fe-spine")]
        assert max(int(p.split("/")[1]) for p in spine_ports) <= blueprint.FRONT_SPINE_RADIX


def test_rail_design_puts_the_same_gpu_of_each_server_on_the_same_leaf():
    _, links = blueprint.build(Spec(gpus=256))
    by_rail = {}
    for x in links:
        if x.fabric == "backend" and x.a.startswith("gpu-"):
            by_rail.setdefault(x.a_port, set()).add(x.b)
    assert all(len(leaves) == 1 for leaves in by_rail.values())
    assert len(set.union(*by_rail.values())) == 8


def test_large_site_gets_a_core_layer():
    f = size(Spec(gpus=8192, platform="ib-ndr"))
    assert f.tiers == 3 and f.pods == 8 and f.cores > 0


def test_oversubscription_saves_switches_and_costs_bandwidth():
    rows = {(r["design"], r["oversub"]): r for r in topology.compare(Spec(gpus=4096))}
    assert ("rail", 1.67) in rows
    assert rows["rail", 3.0]["switches"] < rows["rail", 1.0]["switches"]
    assert rows["rail", 3.0]["gbps_across_spine"] < rows["rail", 1.0]["gbps_across_spine"]


def test_bom_has_two_transceivers_for_each_optical_link():
    spec = Spec(gpus=256, host_run_m=50)
    _, links = blueprint.build(spec)
    optics = sum(r["quantity"] for r in blueprint.bill_of_materials(spec) if r["part"].startswith("Transceiver"))
    assert optics == 2 * sum(1 for x in links if x.media == "optics + MPO trunk")


def test_bgp_neighbours_agree_from_both_ends():
    spec = Spec(gpus=1024)
    leaf = blueprint.switch_config(spec, "p1-leaf-u01-r1")
    spine = blueprint.switch_config(spec, "p1-spine-01")
    peer = next(x.split()[1] for x in leaf.splitlines() if x.endswith("description p1-spine-01") and "neighbor" in x)
    assert f"ip address {peer}/31" in spine
    with pytest.raises(ValueError):
        blueprint.switch_config(Spec(platform="ib-ndr"), "p1-leaf-u01-r1")


def test_clean_walk_passes_and_sample_walk_names_each_fault():
    spec, leaf = Spec(), "p1-leaf-u01-r1"
    clean = "\n".join(f"{p} {n} {np}" for p, (n, np, _) in bringup.expected_rows(spec, leaf).items())
    assert bringup.check(spec, leaf, clean)["passed"]
    result = bringup.check(spec, leaf, bringup.sample(spec, leaf))
    assert sorted(f["kind"] for f in result["findings"]) == ["link down", "low light", "swapped pair",
                                                            "wrong neighbour"]
    assert result["clean"] == result["expected"] - 5


def test_api_walk_through_and_download_is_not_cached():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    body = client.get("/api/design").json()
    assert body["summary"]["gpus_built"] == 1024
    r = client.get("/api/export/portmap", params={"gpus": 64})
    assert r.headers["cache-control"] == "private, no-store" and r.text.startswith("fabric,")
    assert client.get("/api/design", params={"gpus": 99999}).status_code == 422
    assert client.get("/api/ports", params={"device": "nope"}).status_code == 404
