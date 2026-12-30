"""The files to take away: cluster config, alarm rules and a rollout runbook for one plan."""
from .model import FIELDS_PER_CHECKPOINT, Cluster, ladder


def parallelcluster(c: Cluster) -> str:
    return f"""# AWS ParallelCluster 3 sketch. Replace every <...> and check instance type and region before use.
Region: us-east-2
Image:
  Os: alinux2023
HeadNode:
  InstanceType: c6a.4xlarge
  Networking:
    SubnetId: <head-subnet-id>
  Ssh:
    KeyName: <key-name>
Scheduling:
  Scheduler: slurm
  SlurmQueues:
    - Name: cfd
      ComputeResources:
        - Name: solver
          InstanceType: hpc6a.48xlarge
          MinCount: 0
          MaxCount: {max(c.nodes_now, c.nodes_target)}
          Efa:
            Enabled: true
      Networking:
        SubnetIds:
          - <compute-subnet-id-with-a-/{c.subnet_prefix}>
        PlacementGroup:
          Enabled: {str(c.placement_group).lower()}
SharedStorage:
  - MountDir: /scratch
    Name: scratch
    StorageType: FsxLustre
    FsxLustreSettings:
      StorageCapacity: {c.storage_gib}
      DeploymentType: PERSISTENT_2
      PerUnitStorageThroughput: {c.storage_mb_per_tib}
"""


def alarms(c: Cluster) -> str:
    ips = 2 ** (32 - c.subnet_prefix) - 5
    return f"""# Prometheus rules. The cfd_* metrics are names to export from your own job wrapper and scheduler.
groups:
  - name: cluster-growth
    rules:
      - alert: CheckpointStallHigh
        expr: sum(rate(cfd_checkpoint_stall_seconds_total[30m])) / sum(cfd_running_jobs) > 0.05
        for: 30m
      - alert: ParallelEfficiencyLow
        expr: avg(cfd_parallel_efficiency_ratio) < 0.70
        for: 30m
      - alert: NewFilesOverBudget
        expr: sum(increase(cfd_output_files_total[1d])) > {int(c.new_files_per_day_million * 1e6)}
      - alert: SubnetNearlyFull
        expr: cfd_subnet_free_addresses < {max(8, ips // 10)}
      - alert: NodesNotComingUp
        expr: cfd_slurm_nodes_down + cfd_slurm_nodes_drain > 0.02 * cfd_slurm_nodes_total
        for: 15m
"""


def runbook(c: Cluster) -> str:
    collated = "-fileHandler collated" if c.collated_output else "(one file per rank)"
    lines = ["# Growth runbook (planned figures; measure at each step before the next)", "",
             f"Solver output: {FIELDS_PER_CHECKPOINT} fields per checkpoint {collated}.", ""]
    for r in ladder(c):
        lines.append(f"## {r['nodes']} nodes: {'GO' if r['go'] else 'STOP'}")
        lines += [f"- [ ] {g['name']}: plan {g['value']}, limit {g['limit']}{'' if g['ok'] else '  <-- fails'}" for g in r["gates"]]
        lines.append(f"- [ ] Run a full queue for a day; expect about {r['cases_per_day']} cases at ${r['usd_per_case']} each.")
        lines.append("- Roll back: lower MaxCount to the last good step; finished cases stay on shared storage.")
        lines.append("")
    return "\n".join(lines)


def files(c: Cluster) -> dict:
    return {"cluster-config.yaml": parallelcluster(c), "alarms.yaml": alarms(c), "runbook.md": runbook(c)}
