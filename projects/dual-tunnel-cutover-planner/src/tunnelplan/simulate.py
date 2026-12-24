"""Play the submitted order against the clock, with nobody clearing security associations.

An edit does not touch a running tunnel. The old association carries traffic until its lifetime ends, and only then do
the new settings meet. Times are therefore the latest moment at which a tunnel can still be up.
"""


class _Tunnel:
    def __init__(self, up):
        self.up, self.stuck, self.child, self.ike = up, False, None, None

    def settle(self, now, agreed, carried, child_life, ike_life):
        faults = set(agreed.faults)
        if not carried:
            self.up, self.stuck, self.child, self.ike = False, False, None, None
            return
        if self.stuck and "pfs" in faults:
            return  # the IKE association lives on, so every new child runs into the same PFS mismatch
        self.stuck = False
        self.up = self.up or agreed.comes_up
        if not self.up:
            return
        self.child = (self.child or now + child_life) if faults & {"esp", "pfs"} else None
        self.ike = (self.ike or now + ike_life) if faults & {"ike", "auth"} else None
        if any(x is not None and now >= x for x in (self.child, self.ike)):
            self.stuck = faults == {"pfs"}
            self.up, self.child, self.ike = False, None, None


def submitted(net, step, window):
    stage, live, tunnels, state = net.start(), {}, {}, {}
    lanes, pastes, blocked = {s: [] for s in net.sites}, [], set()
    queue = [(k * step, c) for k, c in enumerate(net.changes)]
    end = max(window, len(queue) * step) + 25 * 60

    def settle(now):
        for site in net.sites:
            for layer in ("outer", "inner"):
                if layer == "inner":
                    carried = {(p.link.dev.name, p.link.tun): p.outer_ok
                               for p in net.site_state(site, stage, live).paths}
                for k in net.links(site, layer, stage):
                    key = (k.dev.name, k.tun)
                    if k.why:
                        live[key] = False
                        continue
                    agreed = net.agreement(k, stage)
                    t = tunnels.setdefault(key, _Tunnel(agreed.comes_up))
                    ends = [net.view(k.dev, stage).tunnels[k.tun], net.view(k.peer_dev, stage).tunnels[k.peer_tun]]
                    t.settle(now, agreed, layer == "outer" or carried[key],
                             max(1, min(e.child_life for e in ends) // 60), max(1, min(e.ike_life for e in ends) // 60))
                    live[key] = t.up
            state[site] = net.site_state(site, stage, live)

    settle(0)
    now = 0
    while now <= end:
        settle(now)
        while queue and queue[0][0] <= now:
            _, c = queue.pop(0)
            d = net.devices[c["device"]]
            st = state.get(d.site)
            ok = d.hub or net.option(d.site, "console") or \
                (st.outer_reachable if d.layer == "outer" else st.usable > 0)
            if d.name in blocked or not ok:
                blocked.add(d.name)
                ok = False
            else:
                stage[d.name] += 1
            pastes.append({"at": now, "id": c["id"], "device": d.name, "applied": ok})
            settle(now)
        for site, st in state.items():
            _extend(lanes[site], now, st)
        waits = [x for t in tunnels.values() for x in (t.child, t.ike) if x is not None and x > now]
        waits += [queue[0][0]] if queue else []
        if not waits:
            break
        now = min(waits)
    for lane in lanes.values():
        lane[-1]["to"] = end
    return {"pastes": pastes, "lanes": [{"site": s, "segments": x} for s, x in lanes.items()], "end": end}


def _extend(lane, now, st):
    seg = {"from": now, "to": now, "paths": st.usable, "leak": bool(st.leaks),
           "why": next((p.leak or p.why[0] for p in st.paths if not p.usable and (p.leak or p.why)), "")}
    if lane and lane[-1]["from"] == now:
        lane.pop()
    if lane:
        lane[-1]["to"] = now
        if (lane[-1]["paths"], lane[-1]["leak"]) == (seg["paths"], seg["leak"]):
            return
    lane.append(seg)
