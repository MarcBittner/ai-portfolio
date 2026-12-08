"""Synthetic evidence for a 16-node, 128-GPU reserved cluster running one 4-node job.

A generator injects exactly one known fault (or none) and returns the raw text a support
engineer would collect: dmesg, nvidia-smi CSV, IB counters, NCCL debug lines, nccl-tests
output, job environment, topology. ``truth`` records what was injected and is never read
by the analyser; the eval scores the analyser against it.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

KINDS = ["xid79", "ecc", "ib_flap", "thermal", "placement", "env", "healthy"]
TITLES = {
    "xid79": "Training job hangs, one rank silent",
    "ecc": "Step time doubles, ECC alarms on a node",
    "ib_flap": "All-reduce bandwidth halves after a maintenance window",
    "thermal": "Throughput sags 25% on the hottest afternoon",
    "placement": "New cluster allocation is 30% slower than the last",
    "env": "Customer's job runs at 3% of expected bandwidth",
    "healthy": "Customer reports slowness; baseline check",
}
CLUSTER_NODES = 16
GPUS_PER_NODE = 8
LEAF_SIZE = 8
EXPECTED_BUSBW = 360.0
BOOT_EPOCH = 1_000_000.0


def node_name(i: int) -> str:
    return f"n{i:02d}"


def leaf_of(node: str) -> str:
    return "L1" if int(node[1:]) <= LEAF_SIZE else "L2"


def pci_bus(gpu: int) -> str:
    return f"0000:{0x18 + gpu * 0x10:02x}:00"


@dataclass
class Incident:
    id: str
    kind: str
    seed: int
    title: str
    job: dict
    dmesg: dict[str, str]
    smi_csv: str
    ib_csv: str
    nccl_log: str
    nccl_tests: str
    job_env: str
    topology: str
    truth: dict = field(default_factory=dict)

    def evidence(self) -> dict[str, str]:
        dm = "\n".join(f"### {n}\n{t}" for n, t in self.dmesg.items() if t) or "(no kernel errors)"
        return {
            "dmesg": dm,
            "nvidia-smi": self.smi_csv,
            "ib counters": self.ib_csv,
            "nccl debug": self.nccl_log,
            "nccl-tests": self.nccl_tests,
            "job env": self.job_env,
            "topology": self.topology,
        }


def _ts(sec: float) -> str:
    return f"[{BOOT_EPOCH + sec:12.6f}]"


def build(kind: str, seed: int = 0) -> Incident:
    if kind not in KINDS:
        raise KeyError(kind)
    rng = random.Random(f"{kind}-{seed}")
    start = rng.randint(1, LEAF_SIZE - 3)
    nodes = [node_name(start + i) for i in range(4)]
    if kind == "placement":
        nodes = [node_name(LEAF_SIZE - 0 + 1), *[node_name(start + i) for i in range(3)]]
        nodes.sort()
    bad = rng.choice(nodes if kind != "placement" else nodes[:1])
    gpu = rng.randrange(GPUS_PER_NODE)
    hca = rng.randrange(GPUS_PER_NODE)
    hot = rng.sample(range(GPUS_PER_NODE), rng.randint(3, 5))

    dmesg = {n: "" for n in nodes}
    env = {"NCCL_DEBUG": "INFO", "NCCL_IB_HCA": "mlx5", "NCCL_SOCKET_IFNAME": "eth0",
           "SLURM_JOB_NAME": "pretrain-llm", "OMP_NUM_THREADS": "8"}
    truth: dict = {"kind": kind, "node": None, "component": None, "attribution": "none",
                   "cause": "healthy", "nodes": nodes}

    smi = ["node,gpu,pci_bus,pci_rev,temp_c,power_w,sm_clock_mhz,throttle,ecc_corr,ecc_uncorr,remap_fail"]
    for n in nodes:
        for g in range(GPUS_PER_NODE):
            row = [n, g, pci_bus(g), "a1", rng.randint(61, 70), rng.randint(520, 640), 1980,
                   "None", rng.randint(0, 3), 0, 0]
            if kind == "healthy" and n == nodes[1] and g == 2:
                row[8] = 9
            if kind == "thermal" and n == bad and g in hot:
                row[4] = rng.randint(88, 93)
                row[6] = rng.randint(1110, 1400)
                row[7] = "HW_THERMAL_SLOWDOWN"
            if kind == "ecc" and n == bad and g == gpu:
                row[9], row[10], row[8] = rng.randint(2, 4), 1, rng.randint(40, 90)
            if kind == "xid79" and n == bad and g == gpu:
                row[3], row[4], row[5], row[6], row[7] = "ff", 0, 0, 0, "N/A"
            smi.append(",".join(str(x) for x in row))

    ib = ["node,hca,state,rate_gbps,symbol_errors,link_downed,xmit_gb,window_h"]
    for n in nodes:
        for h in range(GPUS_PER_NODE):
            row = [n, f"mlx5_{h}", "ACTIVE", 400, rng.randint(0, 3), 0,
                   rng.randint(9000, 9400), 24]
            if kind == "ib_flap" and n == bad and h == hca:
                row[3], row[4], row[5], row[6] = 100, rng.randint(40_000, 90_000), rng.randint(9, 19), 3100
            if kind == "env":
                row[6] = rng.randint(2, 9)
            ib.append(",".join(str(x) for x in row))

    log = []
    for n in nodes:
        if kind == "env":
            log.append(f"{n}:411:480 [0] NCCL INFO NET/Socket : Using [0]eth0:10.8.{n[1:]}.2<0>")
        else:
            ports = " ".join(f"[{i}]mlx5_{i}:1/IB" for i in range(GPUS_PER_NODE))
            log.append(f"{n}:411:480 [0] NCCL INFO NET/IB : Using {ports} ; OOB eth0:10.8.{n[1:]}.2<0>")
    if kind == "xid79":
        r = nodes.index(bad) * GPUS_PER_NODE + gpu
        log.append(f"{bad}:411:512 [{gpu}] NCCL WARN Cuda failure 'unknown error' rank {r}")
        log.append(f"{nodes[0]}:402:530 [0] NCCL WARN Timeout waiting for rank {r}: watchdog collective hang")
    if kind == "ecc":
        log.append(f"{bad}:411:512 [{gpu}] NCCL WARN Cuda failure 'uncorrectable ECC error encountered'")
    if kind == "ib_flap":
        log.append(f"{bad}:411:521 [{hca}] NCCL WARN NET/IB : Got completion from peer with error 12, "
                   f"opcode 0, vendor err 129 (transport retry counter exceeded) mlx5_{hca}")

    if kind == "xid79":
        t = rng.randint(3000, 3500)
        dmesg[bad] = (f"{_ts(t)} NVRM: Xid (PCI:{pci_bus(gpu)}): 79, pid=3481, GPU has fallen off the bus.\n"
                      f"{_ts(t)} NVRM: GPU {pci_bus(gpu)}.0: GPU has fallen off the bus.\n"
                      f"{_ts(t + 2)} pcieport 0000:{0x17 + gpu * 0x10:02x}:00.0: AER: Uncorrected (Fatal) error received")
    if kind == "ecc":
        t = rng.randint(3000, 3500)
        dmesg[bad] = (f"{_ts(t)} NVRM: Xid (PCI:{pci_bus(gpu)}): 48, pid=3481, An uncorrectable double bit error (DBE) "
                      f"has been detected on GPU in the framebuffer.\n"
                      f"{_ts(t + 1)} NVRM: Xid (PCI:{pci_bus(gpu)}): 64, pid=3481, Row remapping failure: "
                      f"all spare rows used on bank 3")
    if kind == "ib_flap":
        t = rng.randint(2000, 3500)
        dmesg[bad] = "\n".join(
            f"{_ts(t + 40 * i)} mlx5_core {pci_bus(hca)}.0: mlx5_ib: mlx5_{hca} port 1 {'Link down' if i % 2 == 0 else 'Link up'}"
            for i in range(6)) + f"\n{_ts(t + 3)} mlx5_core {pci_bus(hca)}.0: Port module event[error]: module 0, Cable error, High Temperature"

    ideal = EXPECTED_BUSBW
    deficit = {"healthy": 0.03, "xid79": 0.62, "ecc": 0.45, "ib_flap": 0.42, "thermal": 0.24,
               "placement": 0.31, "env": 0.965}[kind]
    tests = [f"# nccl-tests all_reduce_perf, 32 ranks, expected_busbw_gbps={ideal:.0f}",
             "size_bytes,busbw_gbps"]
    for size in (1 << 30, 2 << 30, 4 << 30, 8 << 30, 8 << 30, 8 << 30):
        tests.append(f"{size},{ideal * (1 - deficit) * rng.uniform(0.985, 1.015):.1f}")

    topo = [f"JobName=pretrain-llm NodeList={','.join(nodes)} NumNodes=4 Gres=gpu:8",
            f"SwitchTopology: leaf L1=n01-n{LEAF_SIZE:02d} leaf L2=n{LEAF_SIZE + 1:02d}-n{CLUSTER_NODES:02d} "
            "spine uplinks oversubscribed 3:1"]
    topo += [f"{n} leaf={leaf_of(n)}" for n in nodes]

    if kind == "env":
        env["NCCL_IB_DISABLE"] = "1"
    env_text = "\n".join(f"{k}={v}" for k, v in env.items())

    comp = {"xid79": f"gpu{gpu}", "ecc": f"gpu{gpu}", "ib_flap": f"mlx5_{hca}",
            "thermal": "gpus-" + "-".join(str(g) for g in sorted(hot))}
    truth.update(
        node={"placement": None, "env": None, "healthy": None}.get(kind, bad),
        component=comp.get(kind),
        attribution={"xid79": "provider", "ecc": "provider", "ib_flap": "provider",
                     "thermal": "provider", "placement": "ours", "env": "customer",
                     "healthy": "none"}[kind],
        cause={"xid79": "gpu_fell_off_bus", "ecc": "gpu_ecc_failure", "ib_flap": "ib_link_flap",
               "thermal": "thermal_throttle", "placement": "bad_placement",
               "env": "nccl_transport_misconfig", "healthy": "healthy"}[kind],
        gpu=gpu if kind in ("xid79", "ecc") else None,
        hca=hca if kind == "ib_flap" else None,
        hot=sorted(hot) if kind == "thermal" else None,
    )
    return Incident(
        id=f"{kind}-{seed}", kind=kind, seed=seed, title=TITLES[kind],
        job={"name": "pretrain-llm", "nodes": nodes, "gpus": 4 * GPUS_PER_NODE,
             "expected_busbw_gbps": ideal},
        dmesg=dmesg, smi_csv="\n".join(smi), ib_csv="\n".join(ib), nccl_log="\n".join(log),
        nccl_tests="\n".join(tests), job_env=env_text, topology="\n".join(topo), truth=truth,
    )


def sample_incidents() -> list[Incident]:
    return [build(k, 0) for k in KINDS]
