import math

# Made-up prices (dollars per node hour) and queue state.
NODES = {
    ("slurm", "cpu"): {"name": "compute", "cores": 96, "gpus": 0, "price": 3.20, "free": 40, "wait_hours": 1.5},
    ("slurm", "gpu"): {"name": "gpu", "cores": 96, "gpus": 8, "price": 24.00, "free": 4, "wait_hours": 3.0},
    ("kubernetes", "cpu"): {"name": "batch-cpu", "cores": 64, "gpus": 0, "price": 2.40, "free": 30, "wait_hours": 0.1},
    ("kubernetes", "gpu"): {"name": "gpu-pool", "cores": 48, "gpus": 4, "price": 13.00, "free": 6, "wait_hours": 0.3},
}
SPOT_DISCOUNT = 0.65
SPOT_RECLAIMS_PER_NODE_HOUR = 0.03
CHECKPOINT_HOURS = 0.5


def choose(job: dict) -> tuple[str, list[str]]:
    kind = job["kind"]
    one_node = NODES[("kubernetes", "gpu" if job["gpus"] else "cpu")]
    spans = job["cpu_cores"] > one_node["cores"] or job["gpus"] > one_node["gpus"]
    if kind == "serving":
        return "kubernetes", ["It runs all the time: Kubernetes restarts it, probes it and rolls out new versions."]
    if job["coupled"] and spans:
        return "slurm", ["Its processes talk constantly across several nodes: Slurm starts them together on the fast interconnect."]
    if job["shared_data_tb"] >= 20:
        return "slurm", ["It reads a large shared dataset: the parallel filesystem sits beside the Slurm nodes."]
    return "kubernetes", ["It fits pods that run on their own: short wait, and nodes go away when it ends."]


def plan(job: dict) -> dict:
    best, reasons = choose(job)
    platform = best if job["target"] == "auto" else job["target"]
    flavor = "gpu" if job["gpus"] else "cpu"
    node = NODES[(platform, flavor)]
    nodes = max(math.ceil(job["cpu_cores"] / node["cores"]), math.ceil(job["gpus"] / node["gpus"]) if job["gpus"] else 1)
    serving = job["kind"] == "serving"
    hours = 730.0 if serving else job["run_hours"]
    runs = 1 if serving else job["runs_per_month"]
    spot = job["spot"]
    extra = 0.0
    reclaim_chance = 0.0
    if spot and not serving:
        expected = SPOT_RECLAIMS_PER_NODE_HOUR * nodes * hours
        reclaim_chance = 1 - math.exp(-expected)
        lost = CHECKPOINT_HOURS / 2 if job["checkpoints"] else hours / 2
        extra = expected * lost
    wait = 0.0 if serving else node["wait_hours"] * max(1.0, nodes / node["free"])
    finish = None if serving else round(wait + hours + extra, 1)
    price = node["price"] * (1 - SPOT_DISCOUNT if spot else 1)
    monthly = round(nodes * (hours + extra) * runs * price)
    return {
        "recommended": best, "platform": platform, "reasons": reasons, "pool": node["name"], "nodes": nodes,
        "wait_hours": round(wait, 1), "finish_hours": finish, "monthly_cost": monthly,
        "reclaim_chance_percent": round(reclaim_chance * 100),
    }


def findings(job: dict, p: dict) -> list[dict]:
    out = []

    def add(pillar, ok, text, fix=""):
        out.append({"pillar": pillar, "ok": ok, "text": text, "fix": "" if ok else fix})

    serving = job["kind"] == "serving"
    if job["data_class"] == "restricted":
        add("Security", not job["public_endpoint"], "Restricted data stays on private addresses." if not job["public_endpoint"] else "Restricted data behind a public address.", "Turn the public address off and reach it over the VPN.")
    else:
        add("Security", not job["public_endpoint"] or serving, "No public address is needed here." if not job["public_endpoint"] else "A public address on a serving endpoint: put sign-in in front." if serving else "A batch job asks for a public address.", "Turn the public address off.")
    over = p["monthly_cost"] > job["monthly_budget"]
    add("Cost", not over, f"${p['monthly_cost']:,} a month against a budget of ${job['monthly_budget']:,}.", "Use spot capacity with checkpoints, or run it less often." if not job["spot"] else "Run it less often or use fewer cores.")
    if serving:
        add("SLO", not job["spot"], "Serving on on-demand nodes." if not job["spot"] else "Serving only on spot nodes: a reclaim takes the endpoint down.", "Turn spot off for serving.")
    else:
        late = p["finish_hours"] > job["deadline_hours"]
        add("SLO", not late, f"Expected done after {p['finish_hours']} h, deadline {job['deadline_hours']} h (wait {p['wait_hours']} h).", "Ask for more cores, or turn spot off so nothing is rerun.")
        if job["spot"] and not job["checkpoints"]:
            add("SLO", False, f"Spot without checkpoints: {p['reclaim_chance_percent']}% chance a run loses its work.", "Write a checkpoint every 30 minutes.")
    if p["platform"] != p["recommended"]:
        add("Developer experience", False, f"You chose {p['platform']}; this job fits {p['recommended']} better. {p['reasons'][0]}", "Set the target to automatic.")
    else:
        add("Developer experience", True, "Nothing to write by hand: the files below are ready to commit.")
    return out


def _clock(hours: float) -> str:
    m = int(round(hours * 60))
    return f"{m // 60:02d}:{m % 60:02d}:00"


def files(job: dict, p: dict) -> dict:
    name, nodes = job["name"], p["nodes"]
    serving = job["kind"] == "serving"
    cores = math.ceil(job["cpu_cores"] / nodes)
    gpus = math.ceil(job["gpus"] / nodes) if job["gpus"] else 0
    restart = "--requeue" if job["spot"] else "--no-requeue"
    out = {}
    if p["platform"] == "slurm":
        limit = _clock(720 if serving else job["run_hours"] * 1.3)
        lines = ["#!/bin/bash", f"#SBATCH --job-name={name}", f"#SBATCH --partition={p['pool']}{'-spot' if job['spot'] else ''}",
                 f"#SBATCH --nodes={nodes}", f"#SBATCH --ntasks-per-node={gpus or cores}", f"#SBATCH --time={limit}", f"#SBATCH {restart}"]
        if gpus:
            lines.append(f"#SBATCH --gres=gpu:{gpus}")
        lines += ["set -euo pipefail", f"export SCRATCH=/lustre/scratch/{name}/$SLURM_JOB_ID", 'mkdir -p "$SCRATCH"',
                  'srun ./run.sh --out "$SCRATCH"' + (" --resume-latest" if job["checkpoints"] else "")]
        out["job.sbatch"] = "\n".join(lines) + "\n"
        out["cluster-queue.yaml"] = f"""# AWS ParallelCluster queue
- Name: {p['pool']}{'-spot' if job['spot'] else ''}
  CapacityType: {'SPOT' if job['spot'] else 'ONDEMAND'}
  Networking:
    PlacementGroup: {{Enabled: {str(job['coupled']).lower()}}}
  ComputeResources:
    - Name: {p['pool']}
      MinCount: 0
      MaxCount: {nodes}
      Efa: {{Enabled: {str(job['coupled']).lower()}}}
"""
    else:
        gpu_line = f"\n              nvidia.com/gpu: {gpus}" if gpus else ""
        pod = f"""      nodeSelector: {{pool: {p['pool']}}}
      containers:
        - name: {name}
          image: registry.example/{name}:1.4.0
          resources:
            requests:
              cpu: "{max(1, int(cores * 0.9))}"
            limits:
              cpu: "{cores}"{gpu_line}
"""
        if serving:
            out["deployment.yaml"] = f"""apiVersion: apps/v1
kind: Deployment
metadata: {{name: {name}}}
spec:
  replicas: {max(2, nodes)}
  strategy:
    rollingUpdate: {{maxUnavailable: 0, maxSurge: 1}}
  selector: {{matchLabels: {{app: {name}}}}}
  template:
    metadata: {{labels: {{app: {name}}}}}
    spec:
{pod}          readinessProbe:
            httpGet: {{path: /ready, port: 8080}}
"""
        else:
            out["job.yaml"] = f"""apiVersion: batch/v1
kind: Job
metadata: {{name: {name}}}
spec:
  completions: {nodes}
  parallelism: {nodes}
  completionMode: Indexed
  backoffLimit: {6 if job['spot'] else 2}
  activeDeadlineSeconds: {int(job['deadline_hours'] * 3600)}
  template:
    spec:
      restartPolicy: Never
{pod}"""
        out["nodepool.tf"] = f"""resource "aws_eks_node_group" "{p['pool'].replace('-', '_')}" {{
  cluster_name    = var.cluster_name
  node_group_name = "{p['pool']}"
  node_role_arn   = var.node_role_arn
  subnet_ids      = var.private_subnet_ids
  capacity_type   = "{'SPOT' if job['spot'] else 'ON_DEMAND'}"
  labels          = {{ pool = "{p['pool']}" }}
  scaling_config {{
    min_size     = {2 if serving else 0}
    desired_size = {2 if serving else 0}
    max_size     = {max(3, nodes * 2)}
  }}
}}
"""
    if serving:
        expr = f'sum(rate(http_requests_total{{app="{name}",code=~"5.."}}[1h])) / sum(rate(http_requests_total{{app="{name}"}}[1h])) > 14.4 * 0.001'
        alert, why = "ErrorBudgetBurnFast", "99.9% target: the month's error budget would be gone in about two days"
    else:
        expr = f'time() - job_start_time_seconds{{job_name="{name}"}} > {int(job["deadline_hours"] * 3600 * 0.8)}'
        alert, why = "DeadlineAtRisk", "80% of the deadline has passed and the job is still running"
    out["alerts.yaml"] = f"""groups:
  - name: {name}
    rules:
      - alert: {alert}
        expr: '{expr}'
        for: 5m
        labels: {{severity: page}}
        annotations: {{summary: "{why}"}}
"""
    return out


INCIDENTS = {
    "reclaim": ("Spot node taken back", {
        "slurm": ["squeue --job $JOB -o '%i %T %r'   # requeued or failed?", "ls -t /lustre/scratch/$NAME/*/checkpoint* | head -1", "scontrol requeue $JOB   # resumes from the last checkpoint"],
        "kubernetes": ["kubectl get pods -l job-name=$NAME -o wide", "kubectl get events --field-selector reason=Preempted", "Let the Job retry; if backoffLimit is near, move the pool to on-demand for this run."]}),
    "gpu": ("GPU error on a node", {
        "slurm": ["nvidia-smi -q -d ECC,PAGE_RETIREMENT", "scontrol update nodename=$NODE state=drain reason='gpu error'", "scontrol requeue $JOB"],
        "kubernetes": ["dmesg | grep -i xid", "kubectl cordon $NODE", "kubectl drain $NODE --ignore-daemonsets --delete-emptydir-data"]}),
    "disk": ("Shared filesystem filling up", {
        "slurm": ["lfs df -h /lustre", "lfs find /lustre/scratch -mtime +14 --size +10G   # list, ask the owner", "Hold new jobs: scontrol update partitionname=$PARTITION state=down"],
        "kubernetes": ["kubectl get pvc -o wide", "kubectl exec deploy/$NAME -- du -sh /data/* | sort -h | tail", "Grow the volume claim, then fix what writes without expiry."]}),
}


def runbook(kind: str, platform: str) -> dict:
    title, steps = INCIDENTS[kind]
    return {"title": f"{title} ({'Slurm' if platform == 'slurm' else 'Kubernetes'})", "steps": steps[platform]}
