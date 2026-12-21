"""Five planted incidents. Each carries what the on-call engineer sees first: signals plus raw command output."""

INCIDENTS = [
    {
        "id": "INC-101", "severity": "SEV2", "title": "34B training run stalled at step 3,184",
        "affects": {"service": "train-base-34b", "customer": "Research (internal)", "nodes": ["slurm-h100-03"], "partition": "train-h100"},
        "report": "Job 48213 has printed no loss line for 38 minutes; every rank is alive.",
        "signals": ["nccl_timeout", "all_ranks_alive", "ib_link_flaps", "ib_symbol_errors", "single_node_common"],
        "evidence": [
            {"cmd": "sacct -j 48213 --format=JobID,State,Elapsed", "out": "48213  RUNNING  05:41:12"},
            {"cmd": "grep -h NCCL slurm-48213.err | tail -2",
             "out": "slurm-h100-03:7:7 [3] NCCL WARN Timeout waiting for 600s on rank 24\n[Rank 24] watchdog caught collective operation timeout: allreduce"},
            {"cmd": "ssh slurm-h100-03 'perfquery -x | grep SymbolErr; dmesg | grep -c \"ib0: link\"'",
             "out": "SymbolErrorCounter: 18204\n41   # link up/down events in the last hour"},
        ],
    },
    {
        "id": "INC-102", "severity": "SEV2", "title": "Three training nodes stuck in drain",
        "affects": {"service": "train-h100 capacity", "customer": "Research (internal)", "nodes": ["slurm-h100-05", "slurm-h100-06", "slurm-h100-07"], "partition": "train-h100"},
        "report": "Queue wait on train-h100 doubled; sinfo shows 3 of 8 nodes in drain with 'Kill task failed'.",
        "signals": ["slurm_drain_kill_failed", "d_state_processes", "lustre_evicted", "same_mount_all_nodes"],
        "evidence": [
            {"cmd": "sinfo -R -p train-h100", "out": "REASON            NODELIST\nKill task failed  slurm-h100-[05-07]"},
            {"cmd": "ssh slurm-h100-05 'ps -eo stat,pid,wchan:20,cmd | grep ^D'",
             "out": "D  18842 ll_file_io_start   python train.py\nD  18851 ll_file_io_start   python train.py"},
            {"cmd": "ssh slurm-h100-05 'lctl get_param -n osc.*.import | grep state'", "out": "state: EVICTED"},
        ],
    },
    {
        "id": "INC-103", "severity": "SEV3", "title": "Inference node NotReady, replicas evicted",
        "affects": {"service": "chat-70b", "customer": "Enterprise tenants (EU)", "nodes": ["k8s-a100-04"], "partition": "serve-a100"},
        "report": "k8s-a100-04 went NotReady; chat-70b is serving from 5 of 6 nodes and p95 is up 22%.",
        "signals": ["node_notready", "disk_pressure", "imagefs_full", "large_image_layers", "kubelet_gc_lagging"],
        "evidence": [
            {"cmd": "kubectl describe node k8s-a100-04 | grep -A2 Conditions", "out": "DiskPressure   True   KubeletHasDiskPressure"},
            {"cmd": "ssh k8s-a100-04 'df -h /var/lib/containerd'", "out": "/dev/nvme1n1  1.8T  1.7T  61G  97% /var/lib/containerd"},
            {"cmd": "ssh k8s-a100-04 'crictl images | sort -k3 -h | tail -2'",
             "out": "registry/chat-70b   v41   312GB\nregistry/chat-70b   v40   312GB"},
        ],
    },
    {
        "id": "INC-104", "severity": "SEV2", "title": "Embedding latency 3x on one replica",
        "affects": {"service": "embed-ranker", "customer": "Enterprise tenants (FR)", "nodes": ["k8s-a100-02"], "partition": "serve-a100"},
        "report": "p99 for embed-ranker is 3x normal; only requests landing on k8s-a100-02 are slow.",
        "signals": ["one_replica_slow", "xid_63_64", "ecc_remap_failure", "gpu_clock_throttled"],
        "evidence": [
            {"cmd": "ssh k8s-a100-02 'dmesg | grep -i xid | tail -2'", "out": "NVRM: Xid (PCI:0000:8a:00): 64, pid=0, Row Remapper: failed to remap row\nNVRM: Xid (PCI:0000:8a:00): 63, Row remapping event"},
            {"cmd": "ssh k8s-a100-02 'nvidia-smi -q -i 2 -d ROW_REMAPPER | grep -E \"Failure|Pending\"'", "out": "Remapping Failure Occurred : Yes\nPending Remapping : Yes"},
        ],
    },
    {
        "id": "INC-105", "severity": "SEV3", "title": "Node certificates expire in 36 hours",
        "affects": {"service": "serve-a100 control plane", "customer": "All inference tenants", "nodes": ["k8s-a100-01", "k8s-a100-06"], "partition": "serve-a100"},
        "report": "Security scan: kubelet client certificates on two nodes expire in 36h and both run a kernel with an open privilege-escalation advisory.",
        "signals": ["cert_expiring", "rotate_certs_off", "kernel_cve_drift", "csr_pending"],
        "evidence": [
            {"cmd": "ssh k8s-a100-01 'openssl x509 -in /var/lib/kubelet/pki/kubelet-client-current.pem -noout -enddate'", "out": "notAfter=Dec 22 08:00:00 2026 GMT"},
            {"cmd": "grep rotateCertificates /var/lib/kubelet/config.yaml", "out": "rotateCertificates: false"},
            {"cmd": "uname -r", "out": "6.8.0-31-generic   # fixed in 6.8.0-48"},
        ],
    },
]
