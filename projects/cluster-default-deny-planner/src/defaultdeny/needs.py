"""What has to get through: the new connections that Slurm, Open MPI and the listed services open between hosts."""
from dataclasses import dataclass

from .cluster import EPHEMERAL, Inventory, OpenMpi, Service, Slurm, source_addresses
from .spans import Spans


@dataclass(frozen=True)
class Need:
    id: str
    source: str
    to: str
    proto: str
    ports: Spans
    why: str
    breaks: str
    asks: str
    picks: bool = False
    """True when the program picks some port of the range by itself, so every port of it must be open."""
    only: str | None = None


SRUN = "Output, launch and end messages of srun"
SRUN_BREAKS = "srun hangs, no output arrives and the step does not end"


def list_needs(inv: Inventory, slurm: Slurm, mpi: OpenMpi, services: list[Service]) -> list[Need]:
    srun = slurm.srun or EPHEMERAL
    asks = f"slurm.conf line {slurm.srun_line}" if slurm.srun else "slurm.conf has no SrunPortRange, so srun takes any port Linux gives out"
    node = "slurm.conf, SlurmdPort"
    boss = "slurm.conf, SlurmctldPort"
    out = [
        Need("ctl-node", "controller", "compute", "tcp", slurm.node_port, "The controller starts, checks and ends jobs",
             "nodes go down and no job starts", node),
        Need("login-node", "login", "compute", "tcp", slurm.node_port, "srun on a login host starts its tasks",
             "srun from a login host fails", node),
        Need("node-node", "compute", "compute", "tcp", slurm.node_port, "Nodes pass messages on, and jobs start steps on other nodes",
             "jobs on more than one node fail to start", node),
        Need("node-ctl", "compute", "controller", "tcp", slurm.controller_ports, "Nodes register and report the end of jobs",
             "nodes go down and jobs do not end", boss),
        Need("login-ctl", "login", "controller", "tcp", slurm.controller_ports, "sbatch, srun, squeue and scancel",
             "nobody can submit a job", boss),
        Need("srun-login", "compute", "login", "tcp", srun, f"{SRUN} on a login host", SRUN_BREAKS, asks, True),
        Need("srun-login-ctl", "controller", "login", "tcp", srun, "The controller tells srun and salloc about their job",
             "srun misses time limit and node failure messages", asks, True),
        Need("srun-node", "compute", "compute", "tcp", srun, f"{SRUN} inside a batch job", SRUN_BREAKS, asks, True),
        Need("srun-node-ctl", "controller", "compute", "tcp", srun, "The controller tells srun inside a batch job about its step",
             "srun misses time limit and node failure messages", asks, True),
        Need("mpi-data", "compute", "compute", "tcp", mpi.data, "Open MPI data between ranks over TCP",
             "ranks on different nodes wait for each other",
             "openmpi-mca-params.conf, btl_tcp_port_min_v4" if mpi.data_set else
             "openmpi-mca-params.conf sets no range, so Open MPI starts at port 1024", True),
        Need("mpi-control", "compute", "compute", "tcp", mpi.control, "mpirun and its helpers on the other nodes",
             "mpirun stops before the program starts",
             "openmpi-mca-params.conf, oob_tcp_dynamic_ipv4_ports" if mpi.control_set else
             "openmpi-mca-params.conf sets no range, so any port Linux gives out", True),
    ]
    if slurm.pmix_line:
        # Not in SrunPortRange: slurmstepd takes a port from Linux, and no setting gives it a range.
        out.append(Need("pmix", "compute", "compute", "tcp", EPHEMERAL, "PMIx start-up between nodes, in slurmstepd",
                        "Slurm kills MPI jobs that srun starts on more than one node", f"slurm.conf line {slurm.pmix_line}, MpiDefault", True))
    if len(inv.groups["controller"]) > 1:
        out.append(Need("ctl-ctl", "controller", "controller", "tcp", slurm.controller_ports, "The backup controller checks the first one",
                        "the backup cannot see that the first controller is alive", boss))
    if slurm.accounting in inv.hosts and inv.groups["controller"] != [slurm.accounting]:
        out.append(Need("dbd-back", slurm.accounting, "controller", "tcp", slurm.controller_ports, "slurmdbd reports changed accounts and limits",
                        "the controller works with old accounts and limits", "slurm.conf, AccountingStorageHost"))
    if slurm.accounting and (role := inv.role(slurm.accounting)):
        for who, why in (("controller", "The controller writes job records"), ("login", "sacct and sacctmgr")):
            if inv.groups[who] != [slurm.accounting]:
                out.append(Need(f"dbd-{who}", who, role, "tcp", slurm.accounting_port, why,
                                "job records pile up on the controller" if who == "controller" else "sacct fails",
                                "slurm.conf, AccountingStorageHost", only=slurm.accounting))
    out += [Need(f"service-{s.line}", s.source, s.to, s.proto, s.ports, s.why, "this service stops",
                 f"services.csv line {s.line}", s.ports == EPHEMERAL) for s in services]
    return out


def sources(inv: Inventory, need: Need) -> Spans:
    return source_addresses(inv, need.source) or ()


def targets(inv: Inventory, need: Need) -> list[str]:
    return [need.only] if need.only else inv.groups[need.to]
