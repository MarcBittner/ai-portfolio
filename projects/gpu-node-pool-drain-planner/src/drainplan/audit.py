from __future__ import annotations

from drainplan.fleet import DRIVER_PIN, KERNEL_PIN, Node

LIMIT_PCT = 25.0
NEW_DRIVER = "575.57"


def _blast(nodes: list[Node], ids: list[str]) -> dict:
    total = sum(n.gpus for n in nodes)
    g = sum(n.gpus for n in nodes if n.id in ids)
    return {"nodes": len(ids), "gpus": g, "pct_of_fleet_gpus": round(100 * g / total, 1), "limit_pct": LIMIT_PCT}


def _drain(ids: list[str]) -> str:
    return "\n".join(f"kubectl drain {i} --ignore-daemonsets --delete-emptydir-data --timeout=300s" for i in ids)


def findings(nodes: list[Node]) -> list[dict]:
    out: list[dict] = []

    def add(fid, title, sev, cause, ids, evidence, play, attr, value, drain=True):
        if not ids:
            return
        yaml = f"- hosts: {','.join(ids)}\n  serial: 1\n  tasks:\n" + play
        out.append({
            "id": fid, "title": title, "severity": sev, "cause": cause, "nodes": ids, "evidence": evidence,
            "change": {"ansible": yaml, "kubectl": (_drain(ids) + "\n" if drain else "") + "\n".join(
                f"kubectl uncordon {i}" for i in ids), "sets": {attr: value}},
            "blast": _blast(nodes, ids),
        })

    no_rebar = [n.id for n in nodes if not n.rebar]
    add("F-REBAR", "Resizable BAR off: GPU memory mapped through a 256 MiB window", "high",
        "BIOS option 'Above 4G Decoding / Re-Size BAR' was reset by a firmware update; large host-to-GPU copies run in small chunks.",
        no_rebar, [f"{i}: nvidia-smi -q | grep -A2 BAR1 -> BAR1 Total 256 MiB (expected 32768 MiB)" for i in no_rebar],
        "    - name: enable ReBAR via BMC profile\n      ansible.builtin.command: racadm set BIOS.PciSettings.ReBar Enabled\n", "rebar", True)

    p2p = [n.id for n in nodes if not n.p2p]
    add("F-P2P", "PCIe peer-to-peer disabled across the two NUMA domains", "high",
        "ACS is on at the PCIe root ports, so two-GPU tensor-parallel replicas fall back to bouncing through host memory.",
        p2p, [f"{i}: nvidia-smi topo -m -> GPU0<->GPU2 = SYS (crosses UPI/xGMI); p2pBandwidthLatencyTest 1.8 GB/s (expected >20)" for i in p2p],
        "    - name: disable ACS on root ports\n      ansible.builtin.command: setpci -s 00:01.1 ECAP_ACS+6.w=0000\n", "p2p", True)

    drift = [n.id for n in nodes if n.driver not in (DRIVER_PIN, NEW_DRIVER)]
    add("F-DRIVER", f"NVIDIA driver drift: pin is {DRIVER_PIN}", "high",
        "Node was rebuilt from an older image; the GPU operator refuses to schedule the CUDA 12.8 images onto it.",
        drift, [f"{n.id}: nvidia-smi -> driver {n.driver}" for n in nodes if n.id in drift],
        f"    - name: install pinned driver\n      ansible.builtin.apt:\n        name: nvidia-driver-{DRIVER_PIN.split('.')[0]}={DRIVER_PIN}-1\n        state: present\n    - ansible.builtin.reboot:\n", "driver", DRIVER_PIN)

    old = [n.id for n in nodes if n.kernel != KERNEL_PIN]
    add("F-KERNEL", f"Kernel behind the pin ({KERNEL_PIN})", "med",
        "Missing the amdgpu/IOMMU and NUMA balancing fixes the rest of the fleet runs; also fails the compliance scan.",
        old, [f"{n.id}: uname -r -> {n.kernel}" for n in nodes if n.id in old],
        f"    - name: install pinned kernel\n      ansible.builtin.apt:\n        name: linux-image-{KERNEL_PIN}-generic\n    - ansible.builtin.reboot:\n", "kernel", KERNEL_PIN)

    full = [n.id for n in nodes if n.disk_pct >= 90]
    add("F-DISK", "containerd image store at 90%+ (kubelet will start evicting pods)", "high",
        "Image garbage collection is off on the k3s agent, so every model-image rollout leaves old layers behind.",
        full, [f"{n.id}: df /var/lib/rancher/k3s/agent/containerd -> {n.disk_pct}%" for n in nodes if n.id in full],
        "    - name: prune unused images and set GC thresholds\n      ansible.builtin.shell: crictl rmi --prune && k3s-agent-config --image-gc-high 80 --image-gc-low 70\n", "disk_pct", 45, drain=False)

    ids = [n.id for n in nodes if n.driver != NEW_DRIVER]
    out.append({
        "id": "F-ROLL", "title": f"Fleet-wide driver bump {DRIVER_PIN} -> {NEW_DRIVER}", "severity": "info",
        "cause": "Planned rollout for the new CUDA release. Touches every node, so it cannot be approved as one change.",
        "nodes": ids, "evidence": [f"{len(ids)} nodes, all on {DRIVER_PIN} or older"],
        "change": {"ansible": "- hosts: gpu_fleet\n  serial: \"25%\"\n  max_fail_percentage: 0\n  tasks:\n    - ansible.builtin.apt:\n        name: nvidia-driver-575=575.57-1\n    - ansible.builtin.reboot:\n",
                   "kubectl": _drain(ids[:3]) + "\n# ...one batch at a time", "sets": {"driver": NEW_DRIVER}},
        "blast": _blast(nodes, ids),
    })
    return out
