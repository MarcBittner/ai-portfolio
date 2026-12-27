"""Writes default-deny rules from the list of needs, and picks the port ranges that the cluster's files leave open."""
import re

from .cluster import ROLES, Inventory, OpenMpi, Slurm, read_openmpi, read_slurm
from .needs import Need
from .spans import Spans, both, say_addresses, say_ports, spans

BLOCKS = ((61001, 62000), (62001, 63000), (63001, 64000), (64001, 65000))


def fixed_ports(slurm_text: str, mpi_text: str, taken: list[Spans]) -> tuple[Slurm, OpenMpi, list[dict]]:
    """Port ranges above the ones Linux gives out, for each program that has none yet."""
    slurm, mpi = read_slurm(slurm_text), read_openmpi(mpi_text)
    used = spans([p for s in (*taken, slurm.node_port, slurm.controller_ports, slurm.srun or (), mpi.data if mpi.data_set else (),
                              mpi.control if mpi.control_set else ()) for p in s])
    added: list[dict] = []

    def block() -> tuple[int, int]:
        nonlocal used
        free = next((b for b in BLOCKS if not both((b,), used)), BLOCKS[-1])
        used = spans((*used, free))
        return free

    if not slurm.srun:
        lo, hi = block()
        added.append({"file": "slurm.conf", "lines": [f"SrunPortRange={lo}-{hi}"]})
        slurm_text += f"\nSrunPortRange={lo}-{hi}\n"
    lines = []
    if not mpi.data_set:
        lo, hi = block()
        mpi_text = re.sub(r"(?m)^\s*btl_tcp_port_(min|range)_v4\b.*$", "", mpi_text)
        lines += [f"btl_tcp_port_min_v4 = {lo}", f"btl_tcp_port_range_v4 = {hi - lo + 1}"]
    if not mpi.control_set:
        lo, hi = block()
        lines.append(f"oob_tcp_dynamic_ipv4_ports = {lo}-{hi}")
    if lines:
        added.append({"file": "openmpi-mca-params.conf", "lines": lines})
        mpi_text += "\n" + "\n".join(lines) + "\n"
    return read_slurm(slurm_text), read_openmpi(mpi_text), added


def _rule(inv: Inventory, need: Need, note: str) -> str:
    if need.source == "any":
        source = ""
    elif need.source in ROLES:
        source = f"ip saddr @{need.source} "
    elif need.source in inv.groups or need.source in inv.hosts:
        names = inv.groups.get(need.source) or [need.source]
        source = f"ip saddr {{ {say_addresses(inv.addresses(names))} }} "
    else:
        source = f"ip saddr {need.source} "
    to = f"ip daddr {say_addresses(inv.addresses([need.only]))} " if need.only else ""
    ports = say_ports(need.ports)
    ports = f"{{ {ports} }}" if "," in ports else ports
    return f'        {source}{to}{need.proto} dport {ports} accept comment "{note}"'


def write_rules(inv: Inventory, role: str, needs: list[Need], bridge: list[Need] = ()) -> str:
    mine = [n for n in needs if n.to == role]
    extra = [n for n in bridge if n.to == role]
    sets = [f"    set {r} {{ type ipv4_addr; flags interval; elements = {{ {say_addresses(inv.addresses(inv.groups[r]))} }} }}" for r in ROLES]
    lines = ["#!/usr/sbin/nft -f", f"# Default deny for every host in the group {role}.", "flush ruleset", "", "table inet filter {", *sets, "",
             "    chain input {", "        type filter hook input priority filter; policy drop;", "",
             '        iif "lo" accept', "        ct state established,related accept",
             "        icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, nd-router-advert } accept",
             *(f"        ip saddr @{r} icmp type echo-request accept" for r in ROLES), "",
             *(_rule(inv, n, n.why) for n in mine)]
    if extra:
        lines += ["", "        # Bridge for jobs that started before the port ranges were set. Leave these lines out once those jobs have ended.",
                  *dict.fromkeys(_rule(inv, n, "bridge for running jobs") for n in extra)]
    return "\n".join([*lines, "    }", "}", ""])
