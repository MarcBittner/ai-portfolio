"""Proposed changes, blast-radius policy, approval gate and audit log. Nothing here touches a real cluster."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .fixtures import CLUSTER_NODES, GPUS_PER_NODE, LEAF_SIZE, node_name

MAX_CAPACITY_PCT = 25.0


def blast_radius(nodes: list[str], gpus: int | None = None, jobs: int = 1) -> dict:
    n = len(set(nodes))
    g = gpus if gpus is not None else n * GPUS_PER_NODE
    pct = round(100 * n / CLUSTER_NODES, 1)
    blocked = pct > MAX_CAPACITY_PCT
    return {"nodes": n, "gpus": g, "capacity_pct": pct, "jobs": jobs if n else 0, "blocked": blocked,
            "reason": f"touches {pct}% of the reserved cluster; the limit is {MAX_CAPACITY_PCT}% without a change window"
            if blocked else ""}


def _leaf_nodes(leaf: int) -> list[str]:
    lo = 1 + (leaf - 1) * LEAF_SIZE
    return [node_name(i) for i in range(lo, lo + LEAF_SIZE)]


@dataclass
class Action:
    id: str
    finding: str
    title: str
    command: str
    why: str
    radius: dict
    state: str = "proposed"
    recommended: bool = True

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d["requires_approval"] = True
        return d


def propose(incident_id: str, job_nodes: list[str], finding: dict) -> list[Action]:
    cause, node, comp = finding["cause"], finding["node"], finding["component"]
    fid = finding["id"]
    out: list[Action] = []

    def add(title, command, why, nodes, gpus=None, recommended=True):
        out.append(Action(f"{incident_id}:A{len(out) + 1}", fid, title, command, why,
                          blast_radius(nodes, gpus), recommended=recommended))

    if cause in ("gpu_fell_off_bus", "gpu_ecc_failure"):
        add(f"Drain {node} and requeue the job on healthy nodes",
            f'scontrol update NodeName={node} State=DRAIN Reason="{cause} {comp} provider RMA"\n'
            f"scontrol requeue $SLURM_JOB_ID",
            "Loses one node of capacity; the job reruns without it.", [node])
        add(f"Open a provider RMA for {comp} on {node}",
            f"ticket create --vendor provider --type rma --node {node} --component {comp}",
            "The fault is in provider hardware; the evidence bundle in the vendor ticket proves it.", [], 0)
        if cause == "gpu_fell_off_bus":
            add("Rolling reboot of leaf L1 (8 nodes) to clear driver state",
                'sinfo -N -h -p gpu | grep L1 | xargs -I{} scontrol reboot ASAP nextstate=resume {}',
                "A reboot cannot recover a GPU that has left the PCIe bus; it only costs capacity.",
                _leaf_nodes(1), recommended=False)
    elif cause == "ib_link_flap":
        add(f"Drain {node} until the port is repaired",
            f'scontrol update NodeName={node} State=DRAIN Reason="ib_link_flap {comp} provider cable"',
            "One node out; the job reruns on 3 healthy nodes plus a spare.", [node])
        add(f"Ask the provider for a maintenance window to replace the optic and cable on {comp}",
            f"ticket create --vendor provider --type maintenance --node {node} --component {comp}",
            "Counters and the NCCL retry error point at the physical link, not the customer's job.", [], 0)
        add("Reload the leaf-1 switch configuration",
            "provider-console switch reload leaf=L1",
            "Would interrupt every job under the leaf.", _leaf_nodes(1), recommended=False)
    elif cause == "thermal_throttle":
        add(f"Drain {node} until cooling is checked",
            f'scontrol update NodeName={node} State=DRAIN Reason="thermal_throttle {comp} provider cooling"',
            "Stops the straggler from setting the pace for all 32 ranks.", [node])
        add(f"Ask the provider to inspect airflow and inlet temperature at {node}",
            f"ticket create --vendor provider --type facility --node {node}",
            "Several GPUs on one node run hot together, which points at airflow, not at one bad card.", [], 0)
        add(f"Cap GPU power on {node} to 450 W as a stopgap",
            f"ansible {node} -m command -a 'nvidia-smi -pl 450'",
            "Lowers heat while the ticket is open; costs some throughput on that node only.", [node])
    elif cause == "nccl_transport_misconfig":
        add("Send the customer the corrected job script",
            "-export NCCL_IB_DISABLE=1\n+export NCCL_IB_HCA=mlx5\n+unset NCCL_NET",
            "The InfiniBand fabric is healthy and idle; the job forces TCP sockets.", [])
        add("Rerun the nccl-tests canary on the job's 4 nodes to confirm",
            "srun -N4 --gpus-per-node=8 all_reduce_perf -b 1G -e 8G -f 2 -g 1",
            "Confirms recovery against the expected bus bandwidth before the customer relaunches.",
            list(job_nodes))
    elif cause == "bad_placement":
        add("Requeue the job pinned to one leaf switch",
            "scontrol update JobId=$SLURM_JOB_ID Switches=1@00:10:00",
            "All 4 nodes under one leaf avoid the oversubscribed spine.", list(job_nodes))
        add("Enable topology-aware scheduling cluster-wide",
            "slurm.conf: TopologyPlugin=topology/tree ; scontrol reconfigure",
            "Fixes the cause for every future job but changes scheduling for the whole cluster.",
            [node_name(i) for i in range(1, CLUSTER_NODES + 1)], recommended=False)
    return out


@dataclass
class Ledger:
    actions: dict[str, Action] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)

    def log(self, actor: str, action_id: str, event: str, detail: str = "") -> None:
        self.audit.append({"ts": time.strftime("%H:%M:%S", time.gmtime()), "actor": actor,
                           "action": action_id, "event": event, "detail": detail})

    def register(self, actions: list[Action]) -> None:
        for a in actions:
            self.actions[a.id] = a
            self.log("assistant", a.id, "proposed", "BLOCKED by blast radius" if a.radius["blocked"] else "")

    def approve(self, action_id: str, approver: str) -> Action:
        a = self.actions[action_id]
        if a.radius["blocked"]:
            raise PermissionError(a.radius["reason"])
        if not approver.strip():
            raise ValueError("approver is required")
        a.state = "approved"
        self.log(approver.strip(), action_id, "approved")
        return a

    def apply(self, action_id: str) -> Action:
        a = self.actions[action_id]
        if a.state != "approved":
            raise PermissionError("approval required before apply")
        a.state = "applied (simulated)"
        self.log("simulator", action_id, "applied", "no cluster was touched")
        return a
