"""Follows one packet and its answer through the gateway, and says where it is lost."""
from dataclasses import dataclass, field

LAPTOP = "203.0.113.50"
OUTSIDE = "203.0.113.80"
APP = "10.30.0.10"


@dataclass
class Trace:
    ok: bool = True
    reason: str | None = None
    hops: list = field(default_factory=list)
    detail: dict = field(default_factory=dict)

    def step(self, text):
        self.hops.append({"ok": True, "text": text})

    def lost(self, reason, text, **detail):
        self.ok, self.reason, self.detail = False, reason, detail
        self.hops.append({"ok": False, "text": text})
        return self


def _filter(t, host, hook, packet, label):
    v = host.nft.verdict(hook, packet)
    if not v.ok:
        t.lost(f"{hook}-drop", f"{label} is dropped. {v.why[0].upper()}{v.why[1:]}.", packet=packet, near=v.near,
               chain=v.chain)
        return False
    if v.why:
        t.step(f"{label} passes {hook}: {v.why}.")
    return True


def ssh_login(host, port=22):
    """A new SSH connection from the reader's own computer to the gateway."""
    t = Trace()
    here = host.uplink_address
    if not host.links[host.uplink]["up"]:
        return t.lost("link-down", f"{host.uplink} is down, so nothing arrives.", device=host.uplink)
    if not host.has_address(here, host.uplink):
        return t.lost("no-address", f"{host.uplink} no longer has the address {here}.")
    asks = {"in": host.uplink, "saddr": LAPTOP, "daddr": here, "proto": "tcp", "dport": port, "ct": "new"}
    if not _filter(t, host, "input", asks, f"Your SSH packet from {LAPTOP}"):
        return t
    route = host.route_to(LAPTOP)
    if not route or route["dev"] != host.uplink or route.get("via") not in (None, host.uplink_router):
        way = f"through {route['dev']}" + (f" via {route['via']}" if route.get("via") else "") if route else "nowhere"
        return t.lost("reply-route", f"The answer to {LAPTOP} is now sent {way}, not back through "
                                     f"{host.uplink_router}.", route=route)
    back = {"out": host.uplink, "saddr": here, "daddr": LAPTOP, "proto": "tcp", "dport": 50000, "ct": "established"}
    if not _filter(t, host, "output", back, "The answer"):
        return t
    t.step("SSH still gets in.")
    return t


def open_session(host, port=22):
    """Does the SSH session that is already open still get its packets both ways?"""
    route = host.route_to(LAPTOP)
    if not host.links[host.uplink]["up"] or not host.has_address(host.uplink_address, host.uplink) or not route \
            or route["dev"] != host.uplink or route.get("via") not in (None, host.uplink_router):
        return False
    there = {"in": host.uplink, "saddr": LAPTOP, "daddr": host.uplink_address, "proto": "tcp", "dport": port, "ct": "established"}
    back = {"out": host.uplink, "saddr": host.uplink_address, "daddr": LAPTOP, "proto": "tcp", "dport": 50000, "ct": "established"}
    return host.nft.verdict("input", there).ok and host.nft.verdict("output", back).ok


def _next_hop_ok(t, host, dst, route, label):
    """Is there something at the other end? The model knows two networks and what is on them."""
    dev, via = route["dev"], route.get("via")
    if dev == host.uplink:
        inside = dst.startswith(("10.", "192.168."))
        if dst == host.uplink_router or (via == host.uplink_router and not inside):
            return True
        t.lost("no-answer", f"{label}: nothing answers at {via if via and via != host.uplink_router else dst}.")
        return False
    if dst == APP and not via:
        return True
    t.lost("no-answer", f"{label}: nothing answers at {via or dst} on {dev}.")
    return False


def from_gateway(host, dst, proto="icmp", dport=None):
    t = Trace()
    route = host.route_to(dst)
    if not route:
        return t.lost("no-route", f"The gateway has no route to {dst}.", dst=dst)
    t.step(f"The gateway sends it through {route['dev']}.")
    out = {"out": route["dev"], "saddr": route.get("src") or host.address_on(route["dev"]) or "0.0.0.0", "daddr": dst,
           "proto": proto, "dport": dport or 0, "icmp": "echo-request", "ct": "new"}
    if not _filter(t, host, "output", out, "The packet") or not _next_hop_ok(t, host, dst, route, "The packet"):
        return t
    if out["saddr"] not in (host.uplink_address,) and route["dev"] == host.uplink:
        return t.lost("no-way-back", f"{dst} has no way back to {out['saddr']}.")
    back = {"in": route["dev"], "saddr": dst, "daddr": out["saddr"], "proto": proto, "dport": 40000,
            "icmp": "echo-reply", "ct": "established"}
    if _filter(t, host, "input", back, "The answer"):
        t.step(f"The answer from {dst} arrives.")
    return t


def from_app(host, dst, proto="icmp", dport=None):
    """From the app server behind the gateway. Its default route is the gateway's private address."""
    t = Trace()
    lan, door = host.private, "10.30.0.1"
    if not host.links[lan]["up"]:
        return t.lost("link-down", f"{lan} on the gateway is down, so the app server's packet goes nowhere.", device=lan)
    if not host.has_address(door):
        return t.lost("no-gateway-address", f"No interface of the gateway has {door}, the address the app server uses.")
    t.step(f"The app server {APP} sends it to its gateway {door}, in through {lan}.")
    packet = {"in": lan, "saddr": APP, "daddr": dst, "proto": proto, "dport": dport or 0, "icmp": "echo-request", "ct": "new"}
    if host.has_address(dst):
        if _filter(t, host, "input", packet, "The packet"):
            back = {**packet, "in": None, "out": lan, "saddr": dst, "daddr": APP, "dport": 40000, "icmp": "echo-reply",
                    "ct": "established"}
            if _filter(t, host, "output", back, "The answer"):
                t.step("The gateway answers.")
        return t
    if not host.forwarding:
        return t.lost("no-forwarding", "The gateway does not pass packets on: net.ipv4.ip_forward is 0.")
    route = host.route_to(dst)
    if not route:
        return t.lost("no-route", f"The gateway has no route to {dst}.", dst=dst)
    packet["out"] = route["dev"]
    if not _filter(t, host, "forward", packet, f"The packet from {lan} to {route['dev']}"):
        return t
    if route["dev"] != host.uplink:
        _next_hop_ok(t, host, dst, route, "The packet")
        return t
    v = host.nft.verdict("postrouting", packet, "nat")
    if not _filter(t, host, "postrouting", packet, "The packet") or not _next_hop_ok(t, host, dst, route, "The packet"):
        return t
    source = host.address_on(host.uplink) if v.nat == "masquerade" else v.nat
    if source != host.uplink_address:
        text = f"It leaves with the source {source or APP}. " + (
            "No NAT rule matches it. " if not v.nat else "") + f"{dst} has no way back to that address."
        return t.lost("no-nat", text, near=v.near, packet=packet)
    t.step(f"The source becomes {source} ({v.why}).")
    back = {"in": route["dev"], "out": lan, "saddr": dst, "daddr": APP, "proto": proto, "dport": 40000,
            "icmp": "echo-reply", "ct": "established"}
    if _filter(t, host, "forward", back, f"The answer from {route['dev']} to {lan}"):
        t.step("The answer reaches the app server.")
    return t
