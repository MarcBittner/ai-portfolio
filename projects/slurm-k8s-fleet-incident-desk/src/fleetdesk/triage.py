"""Rule base: a hypothesis scores the weight of its signals the incident shows. Every number is re-derivable."""

HYPOTHESES = [
    {"id": "ib-link-flap", "name": "InfiniBand link flapping on one node",
     "weights": {"nccl_timeout": 2, "ib_link_flaps": 4, "ib_symbol_errors": 3, "single_node_common": 2, "all_ranks_alive": 1},
     "explain": "One bad cable or port stalls every collective that crosses it, so the whole job waits on a single node.",
     "plan": [
         {"id": "requeue", "label": "Checkpoint-requeue job 48213 (20 min of work lost at most)", "cmd": "scontrol requeue 48213", "job": "48213"},
         {"id": "drain", "label": "Drain the node so nothing is scheduled on it", "cmd": "scontrol update NodeName=slurm-h100-03 State=DRAIN Reason=\"ib0 flapping\"", "drain": True, "needs": ["requeue"]},
         {"id": "rma", "label": "Open a hardware ticket for the cable and port", "cmd": "ticket create --queue dc-hw --node slurm-h100-03 --part ib-cable", "needs": ["drain"]},
     ]},
    {"id": "nccl-sw", "name": "Collective-library or driver bug",
     "weights": {"nccl_timeout": 2, "all_ranks_alive": 1, "gpu_oom": 4, "xid_63_64": 3},
     "explain": "A software hang would show on every node or leave an out-of-memory or Xid trace; neither is present.", "plan": []},
    {"id": "lustre-evict", "name": "Parallel filesystem client evicted, tasks stuck in D state",
     "weights": {"slurm_drain_kill_failed": 3, "d_state_processes": 3, "lustre_evicted": 4, "same_mount_all_nodes": 2},
     "explain": "The client lost its lock on the storage servers; processes wait in the kernel and Slurm cannot kill them.",
     "plan": [
         {"id": "remount", "label": "Lazy-unmount and remount the stale mount on each node", "cmd": "umount -l /lustre && mount /lustre", "nodes": ["slurm-h100-05", "slurm-h100-06", "slurm-h100-07"]},
         {"id": "resume", "label": "Return the nodes to service", "cmd": "scontrol update NodeName=slurm-h100-[05-07] State=RESUME", "needs": ["remount"], "restore": True},
     ]},
    {"id": "node-fault", "name": "Failed node hardware",
     "weights": {"slurm_drain_kill_failed": 1, "node_notready": 1, "xid_63_64": 1},
     "explain": "Three nodes failing at once on the same mount points at shared storage, not at the nodes.", "plan": []},
    {"id": "imagefs-full", "name": "Container image store full after large model layers",
     "weights": {"node_notready": 2, "disk_pressure": 3, "imagefs_full": 4, "large_image_layers": 3, "kubelet_gc_lagging": 2},
     "explain": "Two 312 GB model images sit on a 1.8 TB disk; image garbage collection starts too late to keep up.",
     "plan": [
         {"id": "cordon", "label": "Cordon the node", "cmd": "kubectl cordon k8s-a100-04", "drain": True},
         {"id": "prune", "label": "Remove the unused previous image", "cmd": "ssh k8s-a100-04 crictl rmi registry/chat-70b:v40", "needs": ["cordon"]},
         {"id": "gc", "label": "Start image GC earlier on the pool", "cmd": "kubelet --image-gc-high-threshold=75 --image-gc-low-threshold=60", "needs": ["prune"]},
         {"id": "uncordon", "label": "Return the node to service", "cmd": "kubectl uncordon k8s-a100-04", "needs": ["gc"], "restore": True},
     ]},
    {"id": "gpu-row-remap", "name": "GPU memory row remap failure",
     "weights": {"one_replica_slow": 2, "xid_63_64": 4, "ecc_remap_failure": 4, "gpu_clock_throttled": 1},
     "explain": "The GPU ran out of spare memory rows. It keeps serving but slowly, and only a reset or replacement clears it.",
     "plan": [
         {"id": "cordon", "label": "Cordon the node; replicas move to the other five", "cmd": "kubectl cordon k8s-a100-02", "drain": True},
         {"id": "drain", "label": "Drain with the PodDisruptionBudget respected", "cmd": "kubectl drain k8s-a100-02 --ignore-daemonsets --delete-emptydir-data", "needs": ["cordon"]},
         {"id": "reset", "label": "Reset the GPU, then return the node if the failure clears", "cmd": "nvidia-smi --gpu-reset -i 2", "needs": ["drain"], "restore": True},
     ]},
    {"id": "cert-rotate", "name": "Kubelet certificate rotation switched off",
     "weights": {"cert_expiring": 4, "rotate_certs_off": 4, "csr_pending": 2, "kernel_cve_drift": 1},
     "explain": "With rotation off the certificate simply runs out; the node then drops out of the cluster.",
     "plan": [
         {"id": "enable", "label": "Turn on rotateCertificates and restart kubelet", "cmd": "sed -i 's/rotateCertificates: false/rotateCertificates: true/' /var/lib/kubelet/config.yaml && systemctl restart kubelet"},
         {"id": "approve", "label": "Approve the pending signing requests", "cmd": "kubectl certificate approve $(kubectl get csr -o name)", "needs": ["enable"]},
     ]},
]

_BY_ID = {h["id"]: h for h in HYPOTHESES}


def rank(signals: list[str]) -> list[dict]:
    seen = set(signals)
    out = []
    for h in HYPOTHESES:
        total = sum(h["weights"].values())
        hit = {s: w for s, w in h["weights"].items() if s in seen}
        score = sum(hit.values()) / total
        if not hit:
            continue
        out.append({
            "id": h["id"], "name": h["name"], "score": round(score, 2),
            "matched": sorted(hit), "missing": sorted(set(h["weights"]) - set(hit)),
            "explain": h["explain"],
        })
    out.sort(key=lambda r: (-r["score"], r["id"]))
    return out


def hypothesis(hid: str) -> dict:
    return _BY_ID[hid]
