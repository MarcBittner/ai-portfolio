"""The commands for one step: guard, paste, prove, keep or go back."""

from . import junos


def step_text(net, change, before, after):
    d = net.devices[change["device"]]
    same = net.view(d, before).tunnels == net.view(d, after).tunnels
    layer = d.layer
    links = [k for s in net.sites for k in net.links(s, layer, after)
             if not same and not k.why and d.name in (k.dev.name, k.peer_dev.name)]
    peers, expect = [], []
    for k in links:
        t = net.view(k.dev, after).tunnels[k.tun]
        peers.append(t.peer if k.dev is d else t.local)
        r = net.agreement(k, after)
        other = k.peer_dev.name if k.dev is d else k.dev.name
        expect.append(f"{other}: IKE {r.ike}; ESP {r.esp.label()}" if r.survives_rekey else
                      f"{other}: stays down until its own change is in")
    body = change["text"].strip("\n").splitlines()
    if d.reader is junos:
        lines = ["configure exclusive", *body, "commit confirmed 10"]
        for p in peers:
            lines += [f"run clear security ike security-associations {p}",
                      f"run show security ike security-associations {p}"]
        if peers:
            lines += ["run clear security ipsec security-associations", "run show security ipsec security-associations"]
        lines += ["commit"]
        back = "Do nothing: the commit rolls back after 10 minutes. By hand: rollback 1, commit."
    else:
        revert = net.view(d, after).can_revert
        lines = [] if revert else ["reload in 10"]
        lines += ["configure terminal revert timer 10" if revert else "configure terminal", *body, "end"]
        tunnels = net.view(d, after).tunnels
        for p in peers:
            vrf = next((t.vrf for t in tunnels.values() if t.peer == p), None)
            lines += [f"clear crypto ikev2 sa remote {p}",
                      f"clear crypto sa peer {'vrf ' + vrf + ' ' if vrf else ''}{p}"]
        lines += ["show crypto ikev2 sa", "show crypto ipsec sa | include peer|pkts"] if peers else \
            ["show ip route static"]
        lines += ["configure confirm" if revert else "reload cancel", "write memory"]
        back = ("Do nothing: the config reverts after 10 minutes." if revert else
                "Do nothing: this gateway has no config archive, so it reloads its saved config after 10 minutes.")
    return {"commands": lines, "expect": expect, "back": back}
