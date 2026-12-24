"""Faults in the package itself. No order of pastes can cure these, so they come first."""

import ipaddress
import re

from . import ios, junos


def weak_offers(net, stage):
    out = []
    for d in net.devices.values():
        seen = set()
        for t in net.view(d, stage).tunnels.values():
            for p in t.ike + t.esp:
                if p.weak() and p.name not in seen:
                    seen.add(p.name)
                    out.append({"device": d.name, "name": p.name, "algs": p.weak()})
    return out


def _lines(net, device, pattern):
    return [{"change": c["id"], "device": device, "line": x.strip()} for c in net.changes if c["device"] == device
            for x in c["text"].splitlines() if re.search(pattern, x)]


def collect(net):
    found, start, end = {}, net.start(), net.end()

    def add(fid, severity, title, detail, fix=None, lines=()):
        found.setdefault(fid, {"id": fid, "severity": severity, "title": title, "detail": detail, "fix": fix,
                               "lines": list(lines)})

    for site in net.sites:
        vendors = {layer: {net.view(d, end).vendor for d in net.at(site, layer)} for layer in ("outer", "inner")}
        if same := vendors["outer"] & vendors["inner"]:
            add(f"vendor:{site}", "stop", f"{site} runs both layers on one vendor",
                f"Outer and inner gateway are both {same.pop()}. One flaw would open both layers, so the layers do not "
                "count as independent.")
        if not net.at(site, "outer") or not net.at(site, "inner"):
            add(f"layer:{site}", "stop", f"{site} has only one layer in the package",
                "Add the config of the missing gateway.")
        now, then = net.site_state(site, start), net.site_state(site, end)
        if not now.usable:
            why = next((w for p in now.paths for w in p.why), "it has no inner tunnel to a hub")
            add(f"down:{site}", "warn", f"{site} has no usable path even before the first paste", why)
        for text in then.problems:
            add(f"outer:{site}:{text}", "stop", f"{site} has an outer tunnel with no other end", text)
        for link in net.links(site, "outer", end):
            _agreement(net, add, link, start, end)
        for p in then.paths:
            if p.link.why:
                add(f"inner:{p.link.dev.name}:{p.link.tun}", "stop",
                    f"{p.link.dev.name} {p.link.tun} has no other end", p.link.why)
                continue
            _agreement(net, add, p.link, start, end)
            for dev, tun, mtu, room in p.oversize:
                add(f"mtu:{dev}:{tun}", "stop", f"{dev} {tun}: MTU {mtu} does not fit through two layers",
                    f"Only {room} bytes fit on this circuit once both layers are added. Pings pass and large packets "
                    f"vanish. {mtu} is the submitted value.", f"Set the MTU of {tun} to {room}",
                    _lines(net, dev, rf"mtu {mtu}\b"))
            if p.why and not p.oversize and not p.agreed_inner.faults and \
                    not (p.agreed_outer and p.agreed_outer.faults) and not _outer_fault(net, p, end):
                add(f"path:{p.link.dev.name}:{p.link.tun}", "stop",
                    f"{p.link.dev.name} {p.link.tun} has no way through the outer layer at the end", p.why[0])
            for w in p.warn:
                add(f"frag:{w}", "warn", "Fragmentation in the gray network", w)
        if not then.paths:
            add(f"dead:{site}", "stop", f"{site} has no inner tunnel to a hub at the end",
                "The planner found no inner tunnel in this site's config, so it cannot say that the site stays up.")
        for p in net.site_state(site, end, {}).paths:
            for gate, address, _ in p.leak_at:
                routes = _null_routes(net, gate, end)
                add(f"leak:{gate}", "stop", f"{gate} lets inner traffic out with one layer when a tunnel drops",
                    f"The tunnel route to {address} disappears with the tunnel and the default route takes over. The "
                    "inner packets then leave on the black circuit without the outer layer.",
                    f"Paste first on {gate}: {'; '.join(routes)}" if routes else None)
    for w in weak_offers(net, end):
        add(f"weak:{w['device']}:{w['name']}", "warn", f"{w['device']} still offers {w['name']} at the end",
            f"{', '.join(w['algs'])} is outside the target suite.")
    return sorted(found.values(), key=lambda f: (f["severity"] != "stop", f["id"]))


def _outer_fault(net, path, stage):
    """True when a fault of the outer tunnel itself is already reported for this gateway."""
    site = path.link.dev.site
    return any(k.why or net.agreement(k, stage).faults for k in net.links(site, "outer", stage))


def _agreement(net, add, link, start, end):
    if link.why:
        return
    faults = dict(net.agreement(link, end).faults)
    text = faults.pop("pfs", None)
    if text:
        dev = _pfs_owner(net, link, start, end)
        lines = _lines(net, dev, r"perfect-forward-secrecy|set pfs")
        add(f"pfs:{dev}", "stop", f"{dev} asks for a PFS group its peer does not have",
            f"{text}, up to {_life(net, link, end)} minutes after a check that looked good.",
            f"Drop the PFS line from the {dev} change" if lines else None, lines)
    for kind, why in faults.items():
        add(f"{kind}:{link.dev.name}:{link.tun}", "stop",
            f"{link.dev.name} and {link.peer_dev.name} never agree, even when every change is in", why)


def _life(net, link, stage):
    ends = net.view(link.dev, stage).tunnels[link.tun], net.view(link.peer_dev, stage).tunnels[link.peer_tun]
    return min(t.child_life for t in ends) // 60


def _pfs_owner(net, link, start, end):
    for dev, tun in ((link.dev, link.tun), (link.peer_dev, link.peer_tun)):
        old = net.view(dev, start).tunnels.get(tun)
        if old and old.pfs != net.view(dev, end).tunnels[tun].pfs:
            return dev.name
    return link.dev.name


def _null_routes(net, gate, stage):
    d = net.devices[gate]
    if d.reader is not ios:
        return []
    v = net.view(d, stage)
    out = []
    for r in v.routes:
        if r.target in v.tunnels:
            n = ipaddress.ip_network(r.network)
            out.append(f"ip route {'vrf ' + r.vrf + ' ' if r.vrf else ''}{n.network_address} {n.netmask} Null0 250")
    return out


def apply_fix(net, changes, fid):
    """Edit the change list for one finding."""
    kind, dev = fid.split(":")[:2]
    mine = [c for c in changes if c["device"] == dev]
    if kind == "leak":
        text = "".join(r + "\n" for r in _null_routes(net, dev, net.end()))
        changes.insert(0, {"id": next_id(changes), "device": dev, "title": "Close the one-layer route", "text": text})
        return
    if kind == "pfs":
        for c in mine:
            c["text"] = "".join(x + "\n" for x in c["text"].splitlines()
                                if not re.search(r"perfect-forward-secrecy|^\s*set pfs\b", x))
        return
    tun = fid.split(":")[2]
    room = next(o[3] for s in net.sites for p in net.site_state(s, net.end()).paths for o in p.oversize
                if o[:2] == (dev, tun))
    if net.devices[dev].reader is junos:
        stem = f"set interfaces st0 unit {tun.split('.')[-1]} family inet mtu"
        for c in mine:
            if stem in c["text"]:
                c["text"] = re.sub(rf"{re.escape(stem)} \d+", f"{stem} {room}", c["text"])
        line = f"{stem} {room}\n"
        if any(line.strip() in c["text"] for c in mine):
            return
    else:
        line = f"interface {tun}\n ip mtu {room}\n"
    if mine:
        mine[-1]["text"] = mine[-1]["text"].rstrip("\n") + "\n" + line
    else:
        changes.append({"id": next_id(changes), "device": dev, "title": "Correct the MTU", "text": line})


def next_id(changes):
    used = [int(m[1]) for c in changes if (m := re.match(r"C(\d+)", c["id"]))]
    return f"C{max(used, default=0) + 1:02d}"
