"""Expected numbers were worked out on paper first; the sums are in the comments."""
import pytest
from helpers import DESIGN, run, without

from pathdesk.report import analyze
from pathdesk.rules import max_min, pcie_gb_s, wire_gb_s


def ids(items):
    return [i["id"] for i in items]


def gate(report, key):
    return next(g for g in report["gates"] if g["key"] == key)


def test_pcie_link_after_encoding_and_packet_headers():
    # 32 GT/s x 16 lanes / 8 = 64 GB/s; x 128/130 = 63.015; x 256/(256+24) = 57.614
    assert pcie_gb_s(32, 16, 256) == pytest.approx(57.614, abs=0.001)
    assert pcie_gb_s(32, 8, 256) == pytest.approx(28.807, abs=0.001)
    # Gen2 uses 8b/10b: 5 x 8 / 8 x 0.8 = 4; x 256/280 = 3.657
    assert pcie_gb_s(5, 8, 256) == pytest.approx(3.657, abs=0.001)


def test_wire_after_headers_and_loss():
    # 400 Gb/s = 50 GB/s; x 4096/4178 = 49.019; at 1024: x 1024/1106 = 46.293
    assert wire_gb_s(400, 4096, 0, 12) == pytest.approx(49.019, abs=0.001)
    assert wire_gb_s(400, 1024, 0, 12) == pytest.approx(46.293, abs=0.001)
    # 12 us in flight = 49.019e9 x 12e-6 / 4096 = 143.61 packets, 0.5% lost:
    # 0.995 / (0.995 + 143.61 x 0.005) = 0.5808, so 28.47
    assert wire_gb_s(400, 4096, 0.005, 12) == pytest.approx(28.47, abs=0.01)


def test_max_min_shares_what_a_slow_flow_leaves():
    # a is held at 2 by x; b takes the 8 left on y
    rates, binding = max_min({"a": ["x", "y"], "b": ["y"]}, {"x": 2, "y": 10})
    assert rates == {"a": 2, "b": 8}
    assert binding == {"a": "x", "b": "y"}


def test_first_run_is_held_by_the_host_memory_copy_everywhere():
    r = analyze(DESIGN, run(1))
    # 35 GB/s per socket / 4 GPUs = 8.75, below every other fault
    assert [g["ceiling"] for g in r["gpus"]] == [8.75] * 8
    assert {g["held_by"] for g in r["gpus"]} == {"path"}
    assert not r["signable"]
    assert r["gpus"][0]["measured"] == pytest.approx(8.31, abs=0.01)  # gdsio prints GiB/s


def test_plan_names_what_is_needed_and_leaves_what_costs_nothing():
    r = analyze(DESIGN, run(1))
    assert set(ids(r["plan"])) == {"gds", "acs", "link:mlx5_2", "pfc-switch:mlx5_3"}
    # 46.293 / 2 = 23.15 is above 22 / 0.96 = 22.92
    assert ids(r["leave"]) == ["mtu:mlx5_1"]
    first = r["plan"][0]
    assert first["id"] == "gds"
    # After it, sockets give 40 / 4 = 10 through the root complex
    assert first["after"] == 10
    assert all(s["alone"] == 8.75 for s in r["plan"][1:]), "hidden behind the copy, each buys nothing alone"
    assert r["plan"][-1]["after"] == pytest.approx(23.15, abs=0.01)
    assert set(ids(r["blockers"])) >= {"topology-policy", "version:driver"}


def test_no_fix_in_the_plan_can_be_dropped():
    r = analyze(DESIGN, run(1))
    plan = set(ids(r["plan"]))
    for drop in plan:
        rest = analyze(DESIGN, run(1), assume=plan - {drop})
        assert min(g["ceiling"] for g in rest["gpus"]) < r["needed_ceiling"], drop
    assert min(g["ceiling"] for g in analyze(DESIGN, run(1), assume=plan)["gpus"]) >= r["needed_ceiling"]


@pytest.mark.parametrize("promise, needed, reachable", [
    (8, set(), True),            # 8 / 0.96 = 8.33, the copy path gives 8.75
    (9, {"gds"}, True),          # 9.375, the root complex gives 10
    (22, {"gds", "acs", "link:mlx5_2", "pfc-switch:mlx5_3"}, True),
    (23, {"gds", "acs", "link:mlx5_2", "pfc-switch:mlx5_3", "mtu:mlx5_1"}, True),  # 23.96 > 23.15
    (24, {"gds", "acs", "link:mlx5_2", "pfc-switch:mlx5_3", "mtu:mlx5_1"}, False),  # 25 > 49.019 / 2
])
def test_the_promise_changes_the_plan(promise, needed, reachable):
    r = analyze(DESIGN, run(1), promise=promise)
    assert set(ids(r["plan"])) == needed
    assert r["reachable"] is reachable
    assert r["best_promise"] == 23.5  # 24.51 x 0.96 = 23.53, rounded down


def test_design_limit_moves_with_the_storage():
    # 6 servers x 25 = 150 for 8 GPUs = 18.75, x 0.96 = 18.0
    r = analyze(DESIGN.replace("servers: 8", "servers: 6"), run(3))
    assert not r["reachable"]
    assert r["best_promise"] == 18.0
    assert r["design_limit"] == "storage"


def test_fix_lost_at_reboot():
    r = analyze(DESIGN, run(2))
    changes = {c["id"]: c["status"] for c in r["changes"]}
    assert changes["acs"] == "lost at reboot"
    assert changes["gds"] == "held over a reboot"
    assert [g["ceiling"] for g in r["gpus"][:4]] == [10] * 4
    assert ids(r["plan"]) == ["acs"]
    assert not gate(r, "reboot")["ok"]


def test_fix_that_works_but_never_saw_a_reboot_does_not_sign():
    r = analyze(DESIGN, run(3).replace("2026-03-11 14:25:40", "2026-03-11 09:12:07"))
    assert r["changes"][-1]["status"] == "not proven over a reboot"
    assert not r["signable"]


def test_fix_that_did_not_take():
    r = analyze(DESIGN, run(2).replace("2026-03-11 09:12:07", "2026-03-11 08:00:00"))
    assert {c["id"]: c["status"] for c in r["changes"]}["acs"] == "did not take"


def test_clean_run_signs_with_the_mtu_as_a_known_exception():
    r = analyze(DESIGN, run(3))
    assert r["signable"], [g for g in r["gates"] if not g["ok"]]
    assert ids(r["leave"]) == ["mtu:mlx5_1"]
    assert not analyze(DESIGN, run(3), promise=23)["signable"]


def test_assumed_fixes_never_sign():
    r = analyze(DESIGN, run(3), assume={"mtu:mlx5_1"})
    assert r["gpus"][2]["ceiling"] == pytest.approx(24.51, abs=0.01)
    assert not r["signable"]


def test_slow_result_the_capture_cannot_explain_blames_nobody():
    slow = run(3).replace("-d 7 -w", "-d 7 -w").split("##> gdsio -D /mnt/lab/gpu7")
    body = slow[1].split("Throughput: ")
    capture = slow[0] + "##> gdsio -D /mnt/lab/gpu7" + body[0] + "Throughput: 12.000000 " + body[1].split(" ", 1)[1]
    r = analyze(DESIGN, capture)
    assert r["gpus"][7]["fit"] == "unexplained"
    assert not gate(r, "explained")["ok"]
    assert r["plan"] == []


def test_result_above_the_ceiling_is_called_out():
    r = analyze(DESIGN.replace("gb_s_per_socket: 35", "gb_s_per_socket: 20"), run(1))
    assert {g["fit"] for g in r["gpus"]} == {"above the ceiling"}
    assert not gate(r, "explained")["ok"]


@pytest.mark.parametrize("head", [
    "uptime", "uname", "ofed_info", "nvidia-smi", "rdma sysfs", "ibv_devinfo", "lspci", "lsmod",
    "gdscheck", "mlnx_qos -i ens2np0", "gdsio -D /mnt/lab/gpu3", "kubelet", "switch", "change log"])
def test_what_was_not_captured_is_unknown_not_fine(head):
    r = analyze(DESIGN, without(run(3), head))
    assert not r["signable"]
    assert not gate(r, "captured")["ok"]


def test_lspci_without_root_does_not_count_as_acs_off():
    lines = run(2).split("\n")
    capture = "\n".join("\tCapabilities: <access denied>" if "ACSC" in x or "Access Control" in x else x for x in lines)
    r = analyze(DESIGN, capture)
    assert "root" in gate(r, "captured")["detail"]
    assert {c["id"]: c["status"] for c in r["changes"]}["acs"] == "cannot tell"


def test_benchmark_through_the_cpu_is_not_a_measurement():
    r = analyze(DESIGN, run(3).replace("XferType: GPUD", "XferType: CPU_GPU", 1))
    assert r["gpus"][0]["measured"] is None
    assert not r["signable"]


def test_lossless_needs_host_and_switch_to_agree():
    def found(capture, design=DESIGN):
        return [i for i in ids(analyze(design, capture)["findings"]) if i.startswith("pfc")]

    assert found(run(3)) == []
    assert found(run(3).replace("trust state: dscp", "trust state: pcp", 1)) == ["pfc-host:mlx5_0"]
    assert found(run(3).replace("enabled     0   0   0   1", "enabled     0   0   0   0", 1)) == ["pfc-host:mlx5_0"]
    # DSCP 26 lands in class 4 on the switch: paused there, but the pause names a class the host does not use
    assert found(run(3).replace('"26": "3"', '"26": "4"')) == [f"pfc-switch:mlx5_{k}" for k in range(4)]
    # Marking 0 is the host's mistake alone: the leaf is right for the mark it was promised
    assert found(run(3).replace("Global tclass=106", "Global tclass=0", 1)) == ["pfc-host:mlx5_0"]


def test_infiniband_needs_no_pause_classes():
    ib = without(without(run(3), "mlnx_qos"), "switch").replace("link_layer:\t\tEthernet", "link_layer:\t\tInfiniBand")
    r = analyze(DESIGN, ib)
    assert r["signable"], [g for g in r["gates"] if not g["ok"]]


def test_gpu_paired_with_a_nic_on_the_other_socket():
    r = analyze(DESIGN.replace("0: mlx5_0", "0: mlx5_3"), run(3))
    far = next(f for f in r["findings"] if f["id"] == "far:0")
    assert "mlx5_0" in far["fix"]
    # Three GPUs share mlx5_3: 49.019 / 3 = 16.34
    assert r["gpus"][0]["ceiling"] == pytest.approx(16.34, abs=0.01)
    assert "far:0" in ids(r["plan"])


def test_nic_down_and_slow_nic():
    r = analyze(DESIGN, run(3).replace("rate:400 Gb/sec (4X NDR)", "rate:200 Gb/sec (2X NDR)", 1))
    assert "rate:mlx5_0" in ids(r["plan"])
    r = analyze(DESIGN, run(3).replace("state:4: ACTIVE", "state:1: DOWN", 1))
    assert r["gpus"][0]["ceiling"] == 0


def test_versions_nobody_shares():
    design = DESIGN.replace('storage:  ["550", "570"]', 'storage:  ["550", "565"]')
    f = next(f for f in analyze(design, run(3))["findings"] if f["id"] == "version:driver")
    assert "No driver version" in f["fix"]
    assert "Our storage team" in f["fix"]


def test_signed_version_range_includes_its_point_releases():
    assert "version:driver" not in ids(analyze(DESIGN, run(3))["findings"])  # 570.86.15 against a top of 570
    assert "version:driver" in ids(analyze(DESIGN, run(1))["findings"])  # 565.57.01, platform starts at 570


def test_cheaper_partner_is_asked_when_either_fix_would_do():
    # mlx5_1 has a small packet size and light loss; either fix alone gets it over the line
    # 0.02% lost at 1024: 542.5 packets in flight, 0.9998 / (0.9998 + 0.1085) = 0.902, 41.76 / 2 = 20.88
    # loss gone: 23.15. size fixed: 143.6 in flight, 0.972, 47.65 / 2 = 23.83
    capture = run(3).replace("mlx5_1/ports/1/hw_counters/out_of_sequence:0",
                             "mlx5_1/ports/1/hw_counters/out_of_sequence:192262")
    r = analyze(DESIGN, capture)
    assert ids(r["plan"]) == ["mtu:mlx5_1"]  # platform needs 1 day, network 2
    swapped = DESIGN.replace("lead_days: 1}\n  storage", "lead_days: 4}\n  storage")
    assert ids(analyze(swapped, capture)["plan"]) == ["loss:mlx5_1"]


def test_findings_point_at_the_lines_that_prove_them():
    capture = run(1)
    lines = capture.split("\n")
    for f in analyze(DESIGN, capture)["findings"]:
        assert f["evidence"], f["id"]
        for e in f["evidence"]:
            assert lines[e["line"] - 1].strip() == e["text"], f["id"]


def test_a_measured_pass_beats_the_estimate():
    # 22.25 / 0.96 = 23.18 is above the 23.15 ceiling, but the slowest GPU really read 22.28
    r = analyze(DESIGN, run(3), promise=22.25)
    assert r["signable"]
    assert r["plan"] == []


def test_lspci_without_bridges_is_a_gap_not_a_far_nic():
    lines = [x for x in run(3).split("\n") if "\tBus: primary" not in x]
    r = analyze(DESIGN, "\n".join(lines))
    assert not [f for f in r["findings"] if f["id"].startswith("far")]
    assert "bridge" in gate(r, "captured")["detail"]


def test_a_node_with_every_fault_is_answered_quickly():
    import time
    pairs = "\n".join(f"  {g}: mlx5_{g}" for g in range(16))
    ports = "\n".join(f"  mlx5_{g}: Ethernet{g}" for g in range(16))
    head, rest = DESIGN.split("pairs:", 1)
    design = f"{head}pairs:\n{pairs}\n\nleaf_ports:\n{ports}\n\n# Three" + rest.split("# Three", 1)[1]
    c = ["##> nvidia-smi", *[f"{g}, 0000:{g + 16:02x}:00.0, 570.1" for g in range(16)], "##> rdma sysfs"]
    for g in range(16):
        d = f"/sys/class/infiniband/mlx5_{g}"
        c += [f"{d}/device/uevent:PCI_SLOT_NAME=0000:{g + 48:02x}:00.0", f"{d}/ports/1/rate:100 Gb/sec",
              f"{d}/ports/1/state:4: ACTIVE", f"{d}/tc/1/traffic_class:Global tclass=0",
              f"{d}/ports/1/counters/port_rcv_packets:1000", f"{d}/ports/1/hw_counters/out_of_sequence:10"]
    c += ["##> ibv_devinfo"] + [x for g in range(16) for x in (f"hca_id: mlx5_{g}", " active_mtu: 1024 (3)")] + ["##> lspci"]
    c += ["01:00.0 PCI bridge", "\tBus: primary=00, secondary=02, subordinate=03"]
    for bus in [*range(16, 32), *range(48, 64)]:
        c += [f"{bus:02x}:00.0 device", "\tLnkCap: Port #0, Speed 32GT/s, Width x16", "\tLnkSta: Speed 16GT/s, Width x8"]
    started = time.monotonic()
    r = analyze(design, "\n".join(c))
    assert len(r["findings"]) >= 80
    assert time.monotonic() - started < 5


def test_a_fix_done_again_is_judged_by_the_last_time_only():
    acs = [c["status"] for c in analyze(DESIGN, run(3))["changes"] if c["id"] == "acs"]
    assert acs == ["replaced by a later change", "held over a reboot"]


def test_sentences_name_a_partner_with_one_article():
    r = analyze(DESIGN, run(1))
    text = str(r)
    assert "the Our" not in text and "by Linux" not in text
    assert "signed for by the Linux and Kubernetes partner" in text


def test_headline_of_a_thin_capture_stays_short():
    r = analyze(DESIGN, "##> uname -r\n5.14.0-503.26.1.el9_5.x86_64\n")
    assert len(r["detail"]) < 300
    assert "more" in r["detail"]
    assert "kubelet" in gate(r, "captured")["detail"], "the full list stays in the checks"


def test_a_port_that_lists_acs_without_its_setting_is_a_gap():
    cut = "\n".join(x for x in run(3).split("\n") if "ACSCtl:" not in x)
    r = analyze(DESIGN, cut)
    assert not r["signable"]
    assert "ACSCtl" in gate(r, "captured")["detail"]
    # A port without the capability has nothing to redirect with, so that is no gap
    none = "\n".join(x for x in cut.split("\n") if "ACSCap:" not in x and "Access Control Services" not in x)
    assert analyze(DESIGN, none)["signable"]
