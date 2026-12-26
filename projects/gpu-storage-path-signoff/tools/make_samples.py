"""Writes the three invented captures of one lab node. Run from the project folder: python3 tools/make_samples.py"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src/pathdesk/samples"
SWITCHES = [(0x15, 0), (0x37, 0), (0x97, 1), (0xB7, 1)]  # first bus behind each PCIe switch, socket
NETDEVS = ["ens1np0", "ens2np0", "ens3np0", "ens4np0"]
GIB = 1024**3 / 1e9


def bridge(bdf, name, socket, buses, acs):
    ctl = "SrcValid+ TransBlk- ReqRedir+ CmpltRedir+ UpstreamFwd+ EgressCtrl- DirectTrans-" if acs else (
        "SrcValid- TransBlk- ReqRedir- CmpltRedir- UpstreamFwd- EgressCtrl- DirectTrans-")
    lines = [f"{bdf} PCI bridge: {name} (prog-if 00 [Normal decode])", f"\tNUMA node: {socket}",
             "\tBus: primary={:02x}, secondary={:02x}, subordinate={:02x}, sec-latency=0".format(*buses),
             "\t\tDevCtl:\tCorrErr- NonFatalErr- FatalErr- UnsupReq-",
             "\t\t\tMaxPayload 256 bytes, MaxReadReq 128 bytes",
             "\t\tLnkCap:\tPort #0, Speed 32GT/s, Width x16, ASPM not supported",
             "\t\tLnkSta:\tSpeed 32GT/s, Width x16"]
    if acs is not None:
        lines += ["\tCapabilities: [170 v1] Access Control Services",
                  "\t\tACSCap:\tSrcValid+ TransBlk+ ReqRedir+ CmpltRedir+ UpstreamFwd+ EgressCtrl- DirectTrans+",
                  f"\t\tACSCtl:\t{ctl}"]
    return lines + [""]


def endpoint(bdf, name, socket, width):
    down = "" if width == 16 else " (downgraded)"
    return [f"{bdf} {name}", f"\tNUMA node: {socket}",
            "\t\tDevCtl:\tCorrErr- NonFatalErr- FatalErr- UnsupReq-",
            "\t\t\tMaxPayload 256 bytes, MaxReadReq 4096 bytes",
            "\t\tLnkCap:\tPort #0, Speed 32GT/s, Width x16, ASPM not supported",
            f"\t\tLnkSta:\tSpeed 32GT/s, Width x{width}{down}", ""]


def lspci(acs_buses, nic_widths):
    out = []
    for k, (b, socket) in enumerate(SWITCHES):
        acs = b in acs_buses
        out += bridge(f"{b - 1:02x}:01.0", "Intel Corporation Device 352a (rev 04)", socket, (b - 1, b, b + 4), None)
        name = "Broadcom / LSI PEX890xx PCIe Gen 5 Switch (rev b0)"
        out += bridge(f"{b:02x}:00.0", name, socket, (b, b + 1, b + 4), None)
        for port in range(3):
            out += bridge(f"{b + 1:02x}:{port:02x}.0", name, socket, (b + 1, b + 2 + port, b + 2 + port), acs)
        gpu = "3D controller: NVIDIA Corporation GH100 [H100 SXM5 80GB] (rev a1)"
        nic = "Ethernet controller: Mellanox Technologies MT2910 Family [ConnectX-7]"
        out += endpoint(f"{b + 2:02x}:00.0", gpu, socket, 16) + endpoint(f"{b + 3:02x}:00.0", gpu, socket, 16)
        out += endpoint(f"{b + 4:02x}:00.0", nic, socket, nic_widths[k])
    return out


def sysfs(lost):
    out = []
    for k, (b, _) in enumerate(SWITCHES):
        d = f"/sys/class/infiniband/mlx5_{k}"
        out += [f"{d}/device/uevent:PCI_SLOT_NAME=0000:{b + 4:02x}:00.0",
                f"{d}/ports/1/rate:400 Gb/sec (4X NDR)", f"{d}/ports/1/state:4: ACTIVE",
                f"{d}/tc/1/traffic_class:Global tclass=106",
                f"{d}/ports/1/counters/port_rcv_packets:{(240_000_000 + k * 1_310_720) * (4 if k == 1 else 1)}",
                f"{d}/ports/1/hw_counters/out_of_sequence:{lost[k]}",
                f"{d}/ports/1/hw_counters/rp_cnp_handled:{18_204 + 977 * k}"]
    return out


def mlnx_qos():
    maps = [f"\tprio:{p} dscp:" + "".join(f"{d:02d}," for d in range(p * 8 + 7, p * 8 - 1, -1)) for p in range(8)]
    return ["DCBX mode: OS controlled", "Priority trust state: dscp", "dscp2prio mapping:", *maps,
            "default priority:", "Receive buffer size (bytes): 19872,243072,0,0,0,0,0,0,max_buffer_size=2069280",
            "Cable len: 7", "PFC configuration:", "\tpriority    0   1   2   3   4   5   6   7",
            "\tenabled     0   0   0   1   0   0   0   0   ", "\tbuffer      0   0   0   1   0   0   0   0   "]


def leaf(pfc):
    ports = ["Ethernet0", "Ethernet8", "Ethernet16", "Ethernet24"]
    return json.dumps({
        "DSCP_TO_TC_MAP": {"AZURE": {"0": "0", "26": "3", "48": "6"}},
        "PORT": {p: {"alias": f"Eth{i + 1}/1", "mtu": "9100", "speed": "400000"} for i, p in enumerate(ports)},
        "PORT_QOS_MAP": {p: {"dscp_to_tc_map": "AZURE", "pfc_enable": pfc[i], "pfc_to_queue_map": "AZURE"}
                         for i, p in enumerate(ports)}}, indent=2).split("\n")


def capture(date, boot, driver, direct, acs, widths, mtu, lost, pfc, policy, reads, changes):
    s = [f"##> date -Is\n{date}", f"##> uptime -s\n{boot}", "##> uname -r\n5.14.0-503.26.1.el9_5.x86_64",
         "##> ofed_info -s\nOFED-internal-24.10-2.1.8:"]

    def add(head, lines):
        s.append("\n".join([f"##> {head}", *lines]))

    gpus = [f"{b + 2 + i:02X}" for b, _ in SWITCHES for i in range(2)]
    add("nvidia-smi --query-gpu=index,pci.bus_id,driver_version --format=csv,noheader",
        [f"{i}, 00000000:{b}:00.0, {driver}" for i, b in enumerate(gpus)])
    add("rdma link", [f"link mlx5_{k}/1 state ACTIVE physical_state LINK_UP netdev {n} " for k, n in enumerate(NETDEVS)])
    add("rdma sysfs", sysfs(lost))
    verbs = []
    for k, m in enumerate(mtu):
        code = {1024: 3, 4096: 5}[m]
        verbs += [f"hca_id:\tmlx5_{k}", "\ttransport:\t\t\tInfiniBand (0)", "\tfw_ver:\t\t\t\t28.43.2026",
                  "\t\tport:\t1", "\t\t\tstate:\t\t\tPORT_ACTIVE (4)", "\t\t\tmax_mtu:\t\t4096 (5)",
                  f"\t\t\tactive_mtu:\t\t{m} ({code})", "\t\t\tlink_layer:\t\tEthernet", ""]
    add("ibv_devinfo", verbs)
    for n in NETDEVS:
        add(f"mlnx_qos -i {n}", mlnx_qos())
    mods = ["nvidia_uvm           1884160  32", "nvidia_fs             327680  0"]
    if direct:
        mods.append("nvidia_peermem         16384  0")
    add("lsmod", ["Module                  Size  Used by", *mods, "nvidia              11579392  412 nvidia_uvm,nvidia_fs",
                  "mlx5_ib               536576  0", "mlx5_core            2445312  1 mlx5_ib"])
    ok = "Supported" if direct else "Unsupported"
    peer = "Enabled" if direct else "Disabled"
    add("gdscheck -p", [" GDS release version: 1.13.1.3", " nvidia_fs version:  2.24 libcufile version: 2.12",
                        " Platform: x86_64", " ============", " DRIVER CONFIGURATION:", " ============",
                        " NVMe               : Unsupported", " NVMeOF             : Supported",
                        " NFS                : Unsupported", f" Userspace RDMA     : {ok}",
                        f" --Mellanox PeerDirect : {peer}", " =========", " PLATFORM INFO:", " =========",
                        " IOMMU: disabled", " Platform verification succeeded"])
    for g, gb in enumerate(reads):
        gib = gb / GIB
        size = int(gib * 60 * 1024 * 1024)
        add(f"gdsio -D /mnt/lab/gpu{g} -d {g} -w 16 -s 16G -i 1M -x 0 -I 0 -T 60",
            [f"IoType: READ XferType: GPUD Threads: 16 DataSetSize: {size}/268435456(KiB) IOSize: 1024(KiB) "
             f"Throughput: {gib:.6f} GiB/sec, Avg_Latency: {16 * 1048576 / (gb * 1e9) * 1e6:.6f} usecs "
             f"ops: {size // 1024} total_time 60.000000 secs"])
    add("lspci -vvv", lspci(acs, widths))
    add("kubelet configz", [json.dumps({"kubeletconfig": {"cpuManagerPolicy": "static", "topologyManagerPolicy": policy,
                                                         "topologyManagerScope": "pod"}})])
    add("switch config_db.json", leaf(pfc))
    add("change log", changes or ["# none: first run on this node"])
    return "\n".join(s) + "\n"


FIRST = ["2026-03-11T08:10 gds nvidia_peermem loaded and added to modules-load.d",
         "2026-03-11T08:20 version:driver node moved to 570.86.15",
         "2026-03-11T08:25 topology-policy kubelet set to restricted",
         "2026-03-11T08:30 pfc-switch:mlx5_3 leaf port Ethernet24 now pauses classes 3 and 4",
         "2026-03-11T08:40 acs setpci run by hand on six switch ports",
         "2026-03-11T09:02 link:mlx5_2 node powered off, riser seated again"]

RUNS = {
    "run1": dict(date="2026-03-09T16:20:11+00:00", boot="2026-03-08 07:02:45", driver="565.57.01", direct=False,
                 acs={0x15, 0x37}, widths=[16, 16, 8, 16], mtu=[4096, 1024, 4096, 4096],
                 lost=[0, 0, 0, 1_219_661], pfc=["3,4", "3,4", "3,4", "4"], policy="best-effort",
                 reads=[8.31, 8.26, 8.22, 8.29, 8.17, 8.12, 8.24, 8.19], changes=[]),
    "run2": dict(date="2026-03-11T10:05:32+00:00", boot="2026-03-11 09:12:07", driver="570.86.15", direct=True,
                 acs={0x15, 0x37}, widths=[16] * 4, mtu=[4096, 1024, 4096, 4096],
                 lost=[0] * 4, pfc=["3,4"] * 4, policy="restricted",
                 reads=[9.52, 9.48, 9.41, 9.46, 23.61, 23.55, 23.58, 23.64], changes=FIRST),
    "run3": dict(date="2026-03-11T14:50:19+00:00", boot="2026-03-11 14:25:40", driver="570.86.15", direct=True,
                 acs=set(), widths=[16] * 4, mtu=[4096, 1024, 4096, 4096],
                 lost=[0] * 4, pfc=["3,4"] * 4, policy="restricted",
                 reads=[23.62, 23.57, 22.31, 22.28, 23.60, 23.54, 23.57, 23.63],
                 changes=[*FIRST, "2026-03-11T14:10 acs systemd unit clears it at each boot"]),
}

if __name__ == "__main__":
    for run, spec in RUNS.items():
        (OUT / f"{run}.txt").write_text(capture(**spec))
