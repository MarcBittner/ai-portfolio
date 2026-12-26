"""What each layer lets through, what is wrong with it, and which fixes the promise really needs."""
from dataclasses import dataclass, field

from .design import inside, numbers
from .parse import lossless_target, switch_port

LAYERS = {"storage": "Storage servers", "wire": "Network wire", "nic_slot": "NIC slot", "path": "Path into the GPU",
          "gpu_slot": "GPU slot"}
# A read reply on the wire, per packet. Ethernet: preamble and gap 20, header and check 18, IPv4 20, UDP 8, BTH 12, ICRC 4.
ROCE_HEADERS = 82
IB_HEADERS = 26  # LRH 8, BTH 12, ICRC 4, VCRC 2
TLP_HEADERS = 24  # framing and sequence 4, header 16, link check 4


def the(name):
    return name if name.lower().startswith(("the ", "our ")) else f"the {name}"


def pcie_gb_s(gt_s, width, payload):
    encoding = 128 / 130 if gt_s >= 8 else 0.8
    return gt_s * width / 8 * encoding * payload / (payload + TLP_HEADERS)


def wire_gb_s(gbps, mtu, loss, round_trip_us, ethernet=True):
    """Line rate less headers, less go-back-N: one lost packet sends everything in flight again."""
    clean = gbps / 8 * mtu / (mtu + (ROCE_HEADERS if ethernet else IB_HEADERS))
    in_flight = max(1.0, clean * 1e9 * round_trip_us * 1e-6 / mtu)
    return clean * (1 - loss) / (1 - loss + in_flight * loss)


def max_min(flows, capacity):
    """Every flow grows at the same pace until something it crosses is full. Returns the rates and what stopped each."""
    left, rates, binding = dict(capacity), {}, {}
    active = dict(flows)
    while active:
        load = {}
        for uses in active.values():
            for u in uses:
                load[u] = load.get(u, 0) + 1
        tight = min(load, key=lambda u: left[u] / load[u])
        share = left[tight] / load[tight]
        for f in [f for f, uses in active.items() if tight in uses]:
            rates[f], binding[f] = share, tight
            for u in active.pop(f):
                left[u] = max(0.0, left[u] - share)
    return rates, binding


@dataclass
class Finding:
    id: str
    layer: str
    owner: str
    title: str
    why: str
    fix: str
    evidence: list = field(default_factory=list)
    speed: bool = True  # changes the ceiling
    blocks: bool = False  # keeps the design unsigned whatever the speed is


class Node:
    """One capture seen through one design."""

    def __init__(self, cap, design):
        self.cap, self.design = cap, design
        self.pairs = dict(design.pairs)
        self.missing = dict(cap.missing)
        self.bridges = [d for d in cap.pci.values() if d.buses]
        self._shared = {}
        self._gaps()
        self.findings = self._find()
        self.ids = {f.id for f in self.findings}
        self.order = [f.id for f in self.findings]

    # Reading

    def gpu_pci(self, g):
        gpu = self.cap.gpus.get(g)
        return self.cap.pci.get(gpu.bdf) if gpu else None

    def nic_pci(self, name):
        nic = self.cap.nics.get(name)
        return self.cap.pci.get(nic.bdf) if nic and nic.bdf else None

    def above(self, d):
        domain, bus = d.bdf[:4], int(d.bdf[5:7], 16)
        up = [b for b in self.bridges if b.bdf[:4] == domain and b.buses[0] <= bus <= b.buses[1]]
        return sorted(up, key=lambda b: b.buses[1] - b.buses[0])

    def shared_switch(self, a, b):
        """The bridge both sit under, and the switch ports between it and each of them."""
        if (a.bdf, b.bdf) not in self._shared:
            self._shared[a.bdf, b.bdf] = self._find_shared(a, b)
        return self._shared[a.bdf, b.bdf]

    def _find_shared(self, a, b):
        ups, others = self.above(a), {x.bdf for x in self.above(b)}
        top = next((x for x in ups if x.bdf in others), None)
        if not top:
            return None, []
        ports = [x for x in ups + self.above(b) if x.buses[1] - x.buses[0] < top.buses[1] - top.buses[0]]
        return top, ports

    def near_nic(self, g):
        d = self.gpu_pci(g)
        near = [n for n in self.cap.nics if d and (p := self.nic_pci(n)) and self.shared_switch(d, p)[0]]
        return min(near, key=lambda n: sum(1 for x in self.pairs.values() if x == n), default=None)

    def _gaps(self):
        miss, cap = self.missing.setdefault, self.cap
        for g, n in self.pairs.items():
            if "gpus" not in self.missing and g not in cap.gpus:
                miss("gpus", f"GPU {g} of the design is not in it")
            nic = cap.nics.get(n)
            if "sysfs" not in self.missing:
                if not nic or not nic.bdf or nic.gbps is None or nic.active is None:
                    miss("sysfs", f"rate, state or bus address of {n} is not in it")
                elif nic.lost is None or not nic.received:
                    miss("sysfs", f"packet counters of {n} are not in it")
                elif nic.ethernet and nic.tclass is None:
                    miss("sysfs", f"traffic class of {n} is not in it")
            if "verbs" not in self.missing and (not nic or nic.mtu is None):
                miss("verbs", f"active_mtu of {n} is not in it")
            if "pci" not in self.missing:
                for label, d in ((f"GPU {g}", self.gpu_pci(g)), (n, self.nic_pci(n))):
                    if (label == n and "sysfs" in self.missing) or (label != n and "gpus" in self.missing):
                        continue
                    if not d or d.speed is None or d.cap_speed is None:
                        miss("pci", f"link speed of {label} is not in it")
                a, b = self.gpu_pci(g), self.nic_pci(n)
                for port in self.shared_switch(a, b)[1] if a and b else []:
                    if port.has_acs and port.redirect is None:
                        miss("pci", f"the ACSCtl line of switch port {port.bdf[5:]} is not in it")
            if nic and nic.ethernet and "netdevs" not in cap.missing and not nic.qos:
                miss("qos", f"settings of {n} ({nic.netdev or 'no interface name'}) are not in it")
            if nic and nic.ethernet and n not in self.design.leaf_ports:
                miss("switch", f"the design names no leaf port for {n}")
        used = [cap.nics[n] for n in self.pairs.values() if n in cap.nics]
        if used and not any(n.ethernet for n in used):
            for key in ("qos", "switch", "netdevs"):
                self.missing.pop(key, None)
        no_bench = [str(g) for g in self.pairs if g not in cap.bench]
        if no_bench:
            self.missing["bench"] = f"no read result for GPU {', '.join(no_bench[:8])}"
        wrong = [(g, why) for g, (_, _, why) in cap.bench.items() if why and g in self.pairs]
        if wrong:
            self.missing["bench"] = f"GPU {wrong[0][0]}: {wrong[0][1]}"

    # Findings

    def _find(self):
        cap, design, out = self.cap, self.design, []
        nics = list(dict.fromkeys(self.pairs.values()))

        def add(*args, **kw):
            out.append(Finding(*args, **kw))

        self._direct_path(add)
        iommu = cap.gds.get("iommu")
        if iommu and iommu[0]:
            add("iommu", "path", "platform", "The IOMMU is on",
                "Peer-to-peer reads are sent up to the CPU for translation instead of straight across the switch.",
                "Turn the IOMMU off for bare-metal GPU nodes. Virtual machines with passed-through GPUs need it on.",
                [iommu[1]])
        ports = self.redirecting_ports()
        if ports:
            add("acs", "path", "server", f"ACS sends peer-to-peer traffic up to the CPU on {len(ports)} switch ports",
                "Access Control Services redirect each NIC-to-GPU read through the root complex. "
                "Both devices sit under one PCIe switch, so it could go straight across. "
                f"Ports: {', '.join(p[5:] for p in ports)}.",
                "Clear ACS on these ports at every boot, or turn it off in the BIOS. A setpci by hand is gone after a "
                "reboot. Keep ACS on where virtual machines share the node.",
                [cap.pci[p].refs["acs"] for p in ports])
        for g, n in self.pairs.items():
            self._far(add, g, n)
        for label, d, layer in [(f"{n}", self.nic_pci(n), "nic_slot") for n in nics] + [
                (f"gpu{g}", self.gpu_pci(g), "gpu_slot") for g in self.pairs]:
            if d and d.speed and d.cap_speed and (d.speed < d.cap_speed or d.width < d.cap_width):
                add(f"link:{label}", layer, "server",
                    f"{label} runs at {d.speed:g} GT/s x{d.width}, its slot link can do {d.cap_speed:g} GT/s x{d.cap_width}",
                    "The PCIe link trained below what the card can do.",
                    "Seat the card or riser again, then check the slot's lane setting in the BIOS. No command fixes this. "
                    "A GPU also drops its link speed when idle, so capture during the read test.", [d.refs["link"]])
        for n in nics:
            nic = cap.nics.get(n)
            if nic:
                self._wire(add, nic)
        self._policy(add)
        for item, partners in design.supported_versions:
            self._version(add, item, partners)
        return out

    def _direct_path(self, add):
        cap, self.copying = self.cap, False
        user = self.design.storage.transport == "userspace-rdma"
        support = cap.gds.get("Userspace RDMA" if user else "NVMeOF")
        mods = cap.modules if "modules" not in cap.missing else None
        no_fs = mods is not None and "nvidia_fs" not in mods
        if not ((support and not support[0]) or no_fs):
            return
        self.copying = True
        peer = mods is not None and user and "nvidia_peermem" not in mods
        absent = [m for m, gone in (("nvidia_fs", no_fs), ("nvidia_peermem", peer)) if gone]
        evidence = [support[1]] if support else []
        if absent and mods:
            evidence.append(mods["nvidia"])
        add("gds", "path", "platform", "GPU reads fall back to a copy through host memory",
            "GPUDirect Storage reports no direct path" + (f", and {' and '.join(absent)} is not loaded" if absent else "")
            + ". The benchmark still runs and prints no error. Every GPU on a socket then shares one memory copy.",
            f"Load {' and '.join(absent) if absent else 'the GPUDirect modules'} after the RDMA drivers, and at every boot. "
            "With the GPU operator, set driver.rdma.enabled and gds.enabled to true instead.", evidence)

    def redirecting_ports(self):
        ports = {}
        for g, n in self.pairs.items():
            a, b = self.gpu_pci(g), self.nic_pci(n)
            if a and b:
                ports |= {p.bdf: p for p in self.shared_switch(a, b)[1] if p.redirect}
        return sorted(ports)

    def _far(self, add, g, n):
        a, b = self.gpu_pci(g), self.nic_pci(n)
        if not a or not b or not self.bridges or self.shared_switch(a, b)[0]:
            return
        near = self.near_nic(g)
        across = a.socket != b.socket
        where = "the other CPU socket" if across else "another PCIe switch"
        add(f"far:{g}", "path", "platform", f"GPU {g} is fed by {n} on {where}",
            "The read cannot cross one PCIe switch. It goes through the CPU" + (" and the socket link." if across else "."),
            f"Pair GPU {g} with {near}, which sits under the same switch." if near else
            f"No NIC shares a PCIe switch with GPU {g}. Only another slot or server changes that.",
            [r for r in (self.cap.gpus[g].ref, self.cap.nics[n].refs.get("rate")) if r])

    def _wire(self, add, nic):
        design, n = self.design, nic.name
        if nic.active is False:
            add(f"rate:{n}", "wire", "network", f"The port of {n} is down", "No traffic passes.",
                "Check the cable, the optics and the leaf port.", [nic.refs["state"]])
        elif nic.gbps is not None and nic.gbps < design.nic_gbps:
            add(f"rate:{n}", "wire", "network", f"{n} linked at {nic.gbps:g} Gb/s, the design says {design.nic_gbps:g}",
                "The port came up at a lower rate.", "Check the cable, the optics and the leaf port's speed setting.",
                [nic.refs["rate"]])
        if nic.mtu is not None and nic.mtu < 4096:
            add(f"mtu:{n}", "wire", "platform", f"{n} sends {nic.mtu}-byte RDMA packets, not 4096",
                "Small packets spend more of the wire on headers. The RDMA size follows the interface MTU.",
                f"Set the MTU of {nic.netdev or n} to 9000. Check first that the leaf port allows 9100 or more.",
                [nic.refs["mtu"]])
        broken = nic.ethernet and self._lossless(add, nic)
        if not broken and nic.lost and nic.received:
            add(f"loss:{n}", "wire", "network", f"{n} counts {nic.lost:,} packets out of sequence",
                "Pause settings agree on host and switch, so the loss has another cause.",
                "Check optics and FEC errors, then the pause headroom and ECN thresholds on the leaf.", [nic.refs["lost"]])

    def _lossless(self, add, nic):
        cap, n, q = self.cap, nic.name, nic.qos
        if nic.tclass is None:
            return False
        dscp, broken, prio = nic.tclass >> 2, False, None
        loss = [nic.refs["lost"]] if nic.lost else []
        if q:
            prio = q.dscp_prio.get(dscp)
            problem = None
            if q.trust != "dscp":
                problem = f"it sorts by {q.trust}, so the DSCP mark is ignored"
            elif prio is None or not q.pfc[prio]:
                problem = f"DSCP {dscp} lands in priority {prio}, which it never pauses"
            if problem:
                broken = True
                add(f"pfc-host:{n}", "wire", "platform", f"{n} drops storage traffic instead of pausing it",
                    f"On the host, {problem}.",
                    "Trust DSCP, mark storage traffic with DSCP {}, and pause priority {}, as the leaf does.".format(
                        *lossless_target(cap, self.design.leaf_ports.get(n))),
                    [q.refs["trust"], q.refs["pfc"], nic.refs["tclass"], *loss], blocks=True)
        port = self.design.leaf_ports.get(n)
        if broken:  # judge the switch by what the host will send once it is right
            dscp, prio = lossless_target(cap, port)
        if cap.switch and port:
            tc, paused, ref = switch_port(cap, port, dscp)
            if tc is None:
                problem = f"DSCP {dscp} has no class on {port}"
            elif tc not in paused:
                shown = ", ".join(map(str, sorted(paused))) or "none"
                problem = f"DSCP {dscp} lands in class {tc}, but {port} pauses only {shown}"
            elif prio is not None and prio != tc:
                problem = f"DSCP {dscp} is class {tc} on {port} and priority {prio} on the host, so a pause stops the wrong one"
            else:
                return broken
            broken = True
            add(f"pfc-switch:{n}", "wire", "network", f"The leaf drops storage traffic to {n} instead of pausing it",
                f"{problem}. One lost packet makes the sender repeat everything in flight.",
                f"Make {port} pause the class that carries DSCP {dscp}, the same number as on the host.",
                [ref, nic.refs["tclass"], *loss], blocks=True)
        return broken

    def _policy(self, add):
        if self.cap.policy and self.cap.policy[0] not in ("restricted", "single-numa-node"):
            policy, ref = self.cap.policy
            add("topology-policy", "path", "platform", f"Kubernetes may hand out a far NIC (policy \"{policy}\")",
                "The kubelet starts a pod even when its GPU and NIC sit on different sockets. "
                "This run may have been lucky.",
                "Set topologyManagerPolicy to restricted. With single-numa-node, a pod that wants every GPU of a "
                "two-socket node is refused.", [ref], speed=False, blocks=True)

    def _version(self, add, item, partners):
        found = self.cap.versions.get(item)
        if not found or not partners:
            return
        text, ref = found
        names = {o: the(getattr(self.design.partners, o).name) for o in partners}
        out = [names[o] for o, (low, high) in partners.items() if not inside(text, low, high)]
        if not out:
            return
        low_owner = max(partners, key=lambda o: numbers(partners[o][0]))
        high_owner = min(partners, key=lambda o: numbers(partners[o][1]) + (10**9,))
        low, high = partners[low_owner][0], partners[high_owner][1]
        shared = inside(low, low, high)
        fix = (f"Move the node to {low}{f' up to {high}' if high != low else ''}, which every partner signs for." if shared else
               f"No {item} version suits everyone: {names[low_owner]} starts at {low}, {names[high_owner]} stops at {high}. "
               f"One of the two has to qualify more before this can be signed.")
        add(f"version:{item}", "path", "platform" if shared else high_owner,
            f"{'OFED' if item == 'ofed' else item.capitalize()} {text} is not signed for by {' and '.join(out)}",
            "A joint design is supported only where all version ranges overlap.", fix, [ref], speed=False, blocks=True)

    # Ceilings

    def ceilings(self, fixed=frozenset()):
        """GB/s each GPU can get with these findings fixed: rates, what holds each, and the share per layer."""
        cap, design, lab = self.cap, self.design, self.design.lab_limits
        left = self.ids - set(fixed)
        capacity = {"storage": design.storage.servers * design.storage.read_gb_s_per_server}
        flows = {}
        redirecting = "acs" in left
        for g, n in self.pairs.items():
            if f"far:{g}" in self.ids and f"far:{g}" not in left:
                n = self.near_nic(g) or n
            uses = {"storage": "storage"}
            nic, a, b = cap.nics.get(n), self.gpu_pci(g), self.nic_pci(n)
            if nic and nic.gbps is not None:
                capacity[uses.setdefault("wire", f"wire:{n}")] = self._wire_capacity(nic, left)
            for layer, d, label in (("nic_slot", b, n), ("gpu_slot", a, f"gpu{g}")):
                if d and d.speed:
                    capacity[uses.setdefault(layer, f"slot:{label}")] = self._slot_capacity(d, f"link:{label}" in left)
            path = []
            socket = b.socket if b else 0
            ports = self.shared_switch(a, b) if a and b and self.bridges else (True, [])
            if self.copying and "gds" in left:
                path = [f"copy:{socket}"]
                capacity[path[0]] = lab.copy_through_host_memory_gb_s_per_socket
            elif not ports[0] or "iommu" in left or (redirecting and any(p.redirect for p in ports[1])):
                path = [f"root:{socket}"]
                capacity[path[0]] = lab.through_root_complex_gb_s_per_socket
            if a and b and a.socket != b.socket:
                path.append("sockets")
                capacity["sockets"] = lab.between_sockets_gb_s
            flows[g] = (uses, path)
        rates, binding = max_min({g: [*u.values(), *p] for g, (u, p) in flows.items()}, capacity)
        load = {}
        for uses, path in flows.values():
            for u in (*uses.values(), *path):
                load[u] = load.get(u, 0) + 1
        shares, held = {}, {}
        for g, (uses, path) in flows.items():
            shares[g] = {layer: capacity[u] / load[u] for layer, u in uses.items()}
            if path:
                shares[g]["path"] = min(capacity[u] / load[u] for u in path)
            held[g] = next((layer for layer, u in uses.items() if u == binding[g]), "path")
        return rates, held, shares

    def _wire_capacity(self, nic, left):
        n = nic.name
        if f"rate:{n}" in self.ids and f"rate:{n}" not in left:
            gbps = self.design.nic_gbps
        else:
            gbps = nic.gbps if nic.active is not False else 0
        mtu = nic.mtu or 4096
        if f"mtu:{n}" in self.ids and f"mtu:{n}" not in left:
            mtu = 4096
        leaking = left & {f"loss:{n}", f"pfc-host:{n}", f"pfc-switch:{n}"}
        loss = min(1.0, nic.lost / nic.received) if leaking and nic.lost and nic.received else 0
        return wire_gb_s(gbps, mtu, loss, self.design.round_trip_us, nic.ethernet) if gbps else 0

    @staticmethod
    def _slot_capacity(d, slow):
        speed, width = (d.speed, d.width) if slow or not d.cap_speed else (d.cap_speed, d.cap_width)
        return pcie_gb_s(speed, width, d.payload)

    def measured(self, g):
        return self.cap.bench.get(g, (None,))[0]

    def fit(self, g, ceiling):
        measured = self.measured(g)
        if measured is None:
            return "not measured"
        if measured > ceiling * 1.02 + 0.01:
            return "above the ceiling"
        return "unexplained" if measured < ceiling * self.design.explained_from else "explained"

    # The plan

    def lead(self, fid):
        owner = next(f.owner for f in self.findings if f.id == fid)
        return getattr(self.design.partners, owner).lead_days

    def plan(self):
        """The fixes the promise needs, best next step first. None of them can be left out."""
        def slowest(fixed):
            return min(self.ceilings(fixed)[0].values())

        speed = [f.id for f in self.findings if f.speed]
        wanted = self.design.promise_gb_s_per_gpu / self.design.healthy_run_reaches
        now = self.ceilings()[0]
        if all(self.fit(g, now[g]) == "explained" and self.measured(g) >= self.design.promise_gb_s_per_gpu for g in now):
            wanted = min(wanted, slowest(set()))  # measured is measured; the allowance is only an estimate
        best = slowest(set(speed))
        target = min(wanted, best) - 1e-9
        need = list(speed)
        # Longest wait first, so that when either of two fixes would do, the quicker partner is asked.
        shrinking = True
        while shrinking:
            shrinking = False
            for fid in sorted(need, key=lambda i: (-self.lead(i), -self.order.index(i))):
                rest = [x for x in need if x != fid]
                if slowest(set(rest)) >= target:
                    need, shrinking = rest, True
        steps, done, left = [], set(), list(need)
        while left:
            def gain(fid):
                rates = self.ceilings(done | {fid})[0]
                return min(rates.values()), sum(rates.values()), -self.lead(fid)
            nxt = max(left, key=gain)
            left.remove(nxt)
            done.add(nxt)
            steps.append((nxt, slowest(done), slowest({nxt})))
        return steps, wanted, best
