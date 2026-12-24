"""Which sites can pass traffic, for any mix of changed and unchanged gateways."""

import ipaddress
from dataclasses import dataclass, field
from functools import cached_property, lru_cache

from . import ios, junos
from .crypto import esp_capacity, negotiate
from .model import ConfigError, tidy


class PackageError(ValueError):
    pass


@lru_cache(maxsize=20_000)
def _subnet(text):
    return ipaddress.ip_interface(text).network


def dialect(text):
    """Junos when most lines are set lines or the text uses braces, otherwise IOS."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if sum(x.startswith(("set ", "delete ")) for x in lines) * 2 > len(lines) or "{" in text and ";" in text:
        return junos
    return ios


@dataclass
class Device:
    name: str
    site: str
    layer: str
    hub: bool
    reader: object
    configs: list = field(default_factory=list)
    views: list = field(default_factory=list)


@dataclass
class Link:
    """One tunnel seen from the site end, with its other end."""
    dev: Device
    tun: str
    peer_dev: Device | None
    peer_tun: str | None
    why: str | None = None


@dataclass
class Path:
    hub: str
    link: Link
    outer: Link | None = None
    usable: bool = False
    outer_ok: bool = False
    inner_ok: bool = False
    leak: str | None = None
    leak_at: list = field(default_factory=list)
    why: list = field(default_factory=list)
    room: int | None = None
    oversize: list = field(default_factory=list)
    warn: list = field(default_factory=list)
    agreed_outer: object = None
    agreed_inner: object = None


@dataclass
class SiteState:
    paths: list
    outer_reachable: bool
    problems: list

    @cached_property
    def usable(self):
        return sum(p.usable for p in self.paths)

    @cached_property
    def leaks(self):
        return [p.leak for p in self.paths if p.leak]


class Network:
    def __init__(self, devices, changes, settings):
        self.devices, self.settings, self.changes, self.notes = {}, settings, changes, []
        self._links, self._agree, self._sites = {}, {}, {}
        for d in devices:
            if d["name"] in self.devices:
                raise PackageError(f"{d['name']} is in the package twice")
            reader = dialect(d["config"])
            try:
                cfg = reader.load(d["config"])
                dev = Device(d["name"], d["site"], d["layer"], d["hub"], reader, [cfg], [tidy(reader.view(cfg))])
            except ConfigError as e:
                raise PackageError(f"{d['name']}: {e}") from e
            self.devices[d["name"]] = dev
            self.notes += [f"{d['name']}: {n}" for n in dev.views[0].notes]
        for c in changes:
            dev = self.devices.get(c["device"])
            if dev is None:
                raise PackageError(f"{c['id']} is for {c['device']}, which has no config in the package")
            cfg = dev.reader.load_copy(dev.configs[-1])
            try:
                self.notes += [f"{c['id']} {dev.name}: {n}" for n in dev.reader.apply(cfg, c["text"])]
                dev.views.append(tidy(dev.reader.view(cfg)))
            except ConfigError as e:
                raise PackageError(f"{c['id']} {dev.name}: {e}") from e
            dev.configs.append(cfg)
        self.sites = list(dict.fromkeys(d.site for d in self.devices.values() if not d.hub))
        if not self.sites:
            raise PackageError("the package has only hubs. Add the gateways of at least one site")
        self.hubs = [d.name for d in self.devices.values() if d.hub]
        self.relevant = {s: [d.name for d in self.devices.values() if d.site == s or d.hub] for s in self.sites}

    def option(self, site, name):
        return bool(self.settings["sites"].get(site, {}).get(name))

    def at(self, site, layer):
        return [d for d in self.devices.values() if d.site == site and d.layer == layer]

    def view(self, dev, stage):
        return dev.views[stage.get(dev.name, 0)]

    def start(self):
        return {d: 0 for d in self.devices}

    def end(self):
        return {d.name: len(d.views) - 1 for d in self.devices.values()}

    def links(self, site, layer, stage):
        """Pair every tunnel at the site with the hub tunnel that points back at it."""
        key = (site, layer, tuple(stage[d] for d in self.relevant[site]))
        if key not in self._links:
            self._links[key] = self._pair(site, layer, stage)
        return self._links[key]

    def _pair(self, site, layer, stage):
        out = []
        for dev in self.at(site, layer):
            for name, t in self.view(dev, stage).tunnels.items():
                if t.shutdown:
                    continue
                link = Link(dev, name, None, None)
                for h in self.devices.values():
                    if not h.hub or h.layer != layer:
                        continue
                    if any(i.ip == t.peer for i in self.view(h, stage).interfaces.values()):
                        link.peer_dev = h
                        link.peer_tun = next((n for n, x in self.view(h, stage).tunnels.items()
                                              if x.peer == t.local and x.local == t.peer and not x.shutdown), None)
                        break
                if link.peer_dev is None:
                    link.why = f"{dev.name} {name}: no hub in the package owns {t.peer or 'its peer address'}"
                elif link.peer_tun is None:
                    link.why = f"{link.peer_dev.name} has no tunnel back to {t.local or dev.name}"
                out.append(link)
        return out

    def agreement(self, link, stage):
        a_dev, b_dev = link.dev, link.peer_dev
        key = (a_dev.name, link.tun, stage[a_dev.name], b_dev.name, link.peer_tun, stage[b_dev.name])
        if key not in self._agree:
            a, b = self.view(a_dev, stage).tunnels[link.tun], self.view(b_dev, stage).tunnels[link.peer_tun]
            r = negotiate(a.ike, b.ike, a.esp, b.esp, a.pfs, b.pfs, (a.auth_local, a.auth_remote),
                          (b.auth_local, b.auth_remote), (a_dev.name, b_dev.name))
            if a.gre != b.gre:
                r.faults["esp"] = f"{a_dev.name} and {b_dev.name} use different tunnel modes (GRE and plain IPsec)"
            for p in a.problems + b.problems:
                r.faults["ike"] = p if "ike" not in r.faults or r.ike else r.faults["ike"]
            self._agree[key] = r
        return self._agree[key]

    def outer_room(self, link, stage, esp):
        """Largest inner-layer packet the outer tunnel takes whole."""
        a, b = self.view(link.dev, stage), self.view(link.peer_dev, stage)
        ta, tb = a.tunnels[link.tun], b.tunnels[link.peer_tun]
        wire = min(a.interfaces[ta.out_if].mtu, b.interfaces[tb.out_if].mtu)
        room = esp_capacity(wire, esp, nat=self.option(link.dev.site, "nat"), gre=ta.gre)
        return min([room] + [t.mtu for t in (ta, tb) if t.mtu])

    def lookup(self, dev, stage, address, vrf, tunnel_up):
        """Longest prefix, then distance, among routes whose interface is up."""
        view, ip = self.view(dev, stage), ipaddress.ip_address(address)
        for i in view.interfaces.values():
            if i.ip and i.vrf == vrf and not i.name.startswith("Tunnel") \
                    and ip in _subnet(f"{i.ip}/{i.prefix}"):
                return "connected", i.name
        best = None
        for r in view.routes:
            net = _subnet(r.network)
            if r.vrf != vrf or ip not in net:
                continue
            target = r.target or next(
                (i.name for i in view.interfaces.values() if i.ip and i.vrf == vrf and r.next_hop
                 and ipaddress.ip_address(r.next_hop) in _subnet(f"{i.ip}/{i.prefix}")), None)
            if target is None or target in view.tunnels and not tunnel_up(dev.name, target):
                continue
            rank = (net.prefixlen, -r.distance)
            if best is None or rank > best[0]:
                best = (rank, target, r)
        if best is None:
            return "none", None
        if best[1].startswith("Null"):
            return "drop", best[1]
        if best[1] in view.tunnels:
            return "tunnel", best[1]
        return "clear", f"{best[2].network} to {best[1]}"

    def _carrier(self, dev, address, stage):
        """The outer gateway next to an inner gateway, and the VRF of the interface between them."""
        for o in self.at(dev.site, "outer"):
            for i in self.view(o, stage).interfaces.values():
                if i.ip and address and not i.name.startswith("Tunnel") and ipaddress.ip_address(address) in \
                        _subnet(f"{i.ip}/{i.prefix}"):
                    return o, i.vrf
        return None, None

    def site_state(self, site, stage, live=None):
        """`live` gives the running state of tunnels; without it every tunnel is judged as if renegotiated now."""
        if live is not None:
            return self._site_state(site, stage, live)
        key = (site, tuple(stage[d] for d in self.relevant[site]))
        if key not in self._sites:
            self._sites[key] = self._site_state(site, stage, None)
        return self._sites[key]

    def _site_state(self, site, stage, live):
        outer = self.links(site, "outer", stage)
        up, problems = {}, [k.why for k in outer if k.why]
        for k in outer:
            ok = not k.why
            if ok:
                r = self.agreement(k, stage)
                ok = live.get((k.dev.name, k.tun), False) if live is not None else r.survives_rekey
                up[k.peer_dev.name, k.peer_tun] = ok
            up[k.dev.name, k.tun] = ok
        paths = [self._path(k, outer, stage, up, live) for k in self.links(site, "inner", stage)]
        return SiteState(paths, any(up[k.dev.name, k.tun] for k in outer), problems)

    def _path(self, link, outer, stage, up, live):
        p = Path(link.peer_dev.site if link.peer_dev else "?", link)
        if link.why:
            p.why.append(link.why)
            return p
        t = self.view(link.dev, stage).tunnels[link.tun]
        back = self.view(link.peer_dev, stage).tunnels[link.peer_tun]
        r = p.agreed_inner = self.agreement(link, stage)
        p.inner_ok = live.get((link.dev.name, link.tun), False) if live is not None else r.survives_rekey
        ways = []
        for dev, here, there in ((link.dev, t.local, t.peer), (link.peer_dev, back.local, back.peer)):
            gate, vrf = self._carrier(dev, here, stage)
            if gate is None or not there:
                p.why.append(f"{dev.name}: no outer gateway shares a subnet with {here}")
                return p
            kind, via = self.lookup(gate, stage, there, vrf, lambda d, n: up.get((d, n), False))
            ways.append((gate, kind, via))
            if kind == "clear":
                p.leak = (f"{gate.name} would send {dev.name}'s packets for {there} by {via}, "
                          "with one layer of encryption")
                p.leak_at.append((gate.name, there, vrf))
        (gate, kind, via), (far, far_kind, _) = ways
        p.outer = next((k for k in outer if k.dev is gate and k.tun == via), None) if kind == "tunnel" else None
        if p.outer is None:
            home = [k for k in outer if k.dev is gate and k.peer_dev is far and k.peer_tun]
            p.why += [f for k in home for f in self.agreement(k, stage).faults.values()] or \
                [f"{gate.name} has no working tunnel route to {t.peer}"]
        elif far_kind != "tunnel":
            p.why.append(f"{far.name} has no working tunnel route back to {t.local}")
        else:
            p.outer_ok = True
        if not p.inner_ok:
            p.why += list(r.faults.values()) or [f"{link.dev.name} {link.tun} is down"]
        if p.outer and r.esp:
            self._size(p, t, back, r, stage)
        p.usable = p.outer_ok and p.inner_ok and not p.why and not p.leak
        return p

    def _size(self, p, t, back, agreed, stage):
        carrier = p.agreed_outer = self.agreement(p.outer, stage)
        if not carrier.esp:
            return
        outer_room = self.outer_room(p.outer, stage, carrier.esp)
        p.room = esp_capacity(outer_room, agreed.esp, gre=t.gre)
        for dev, end in ((p.link.dev, t), (p.link.peer_dev, back)):
            wire = self.view(dev, stage).interfaces[end.out_if].mtu
            own = 9192 if dev.reader is junos else esp_capacity(wire, agreed.esp, gre=end.gre)
            mtu = end.mtu or own
            if mtu <= p.room:
                continue
            text = (f"{dev.name} {end.name}: MTU {mtu}{'' if end.mtu else ' (default)'}, "
                    f"but only {p.room} bytes fit through both layers")
            if end.df_copied:
                p.oversize.append((dev.name, end.name, mtu, p.room))
                p.why.append(f"{text}. Large packets are dropped")
            else:
                p.warn.append(f"{text}. The outer gateway has to fragment")
