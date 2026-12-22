"""Hop-by-hop evaluation of one connection through DNS, peering, NSGs and the service firewall."""
from ipaddress import ip_address, ip_network

from .estate import SERVICES, SUBNETS

# Azure's built-in rules, evaluated after every custom rule.
_DEFAULTS = {
    "Inbound": [("AllowVnetInBound", 65000, "Allow", "VirtualNetwork"), ("DenyAllInBound", 65500, "Deny", "*")],
    "Outbound": [("AllowVnetOutBound", 65000, "Allow", "VirtualNetwork"),
                 ("AllowInternetOutBound", 65001, "Allow", "Internet"), ("DenyAllOutBound", 65500, "Deny", "*")],
}


def _in(prefix, ip):
    return prefix == "*" or ip_address(ip) in ip_network(prefix)


def _is_private(ip):
    return ip.startswith("10.")


def nsg_verdict(rules, direction, src_ip, dst_ip, port):
    for r in sorted((r for r in rules if r["direction"] == direction), key=lambda r: r["priority"]):
        if _in(r["source"], src_ip) and _in(r["destination"], dst_ip) and r["port"] in ("*", port):
            return r["access"] == "Allow", r["name"], r["priority"]
    for name, priority, access, scope in _DEFAULTS[direction]:
        both_private = _is_private(src_ip) and _is_private(dst_ip)
        if scope == "*" or (scope == "VirtualNetwork" and both_private) or (scope == "Internet" and not _is_private(dst_ip)):
            return access == "Allow", name, priority
    raise AssertionError("unreachable: the last default rule matches everything")


def resolve(cfg, source, service):
    s = SERVICES[service]
    if s["zone"] is None:
        return s["private_ip"], "static record in datacenter DNS"
    vnet = SUBNETS[source]["vnet"]
    if vnet == "onprem":
        if s["zone"] in cfg["onprem_forwards"]:
            return s["private_ip"], f"datacenter DNS forwards {s['zone']} to Azure"
        return s["public_ip"], f"datacenter DNS does not forward {s['zone']}"
    if vnet in cfg["zone_links"].get(s["zone"], []):
        return s["private_ip"], f"{s['zone']} is linked to {vnet}"
    return s["public_ip"], f"{s['zone']} is not linked to {vnet}" if vnet != "internet" else "public DNS"


def _source_ip(source):
    if source == "internet":
        return "198.51.100.7"
    return str(ip_network(SUBNETS[source]["cidr"])[10])


def trace(cfg, source, service):
    s, sub = SERVICES[service], SUBNETS[source]
    src_ip, port = _source_ip(source), s["port"]
    dst_ip, why = resolve(cfg, source, service)
    hops = []

    def hop(name, ok, detail):
        hops.append({"hop": name, "ok": ok, "detail": detail})
        return ok

    def done():
        return {"source": source, "service": service, "port": port,
                "reachable": all(h["ok"] for h in hops), "hops": hops}

    private = _is_private(dst_ip)
    public_open = cfg["public_access"].get(service, False)
    if not hop("DNS", private or public_open, f"{service} resolves to {dst_ip}: {why}"):
        hops[-1]["detail"] += "; public network access is disabled, so the call is refused"
        return done()

    if sub["nsg"]:
        ok, name, prio = nsg_verdict(cfg["nsgs"][sub["nsg"]], "Outbound", src_ip, dst_ip, port)
        if not hop("Source NSG", ok, f"{sub['nsg']} outbound: {name} (priority {prio}) on port {port}"):
            return done()

    if not private:
        hop("Service firewall", public_open, "public network access is " + ("enabled" if public_open else "disabled"))
        return done()

    dst_subnet = next(k for k, v in SUBNETS.items() if k != "internet" and ip_address(dst_ip) in ip_network(v["cidr"]))
    dst_vnet = SUBNETS[dst_subnet]["vnet"]
    if sub["vnet"] != dst_vnet:
        spoke = dst_vnet if sub["vnet"] == "onprem" else sub["vnet"]
        if "onprem" in (sub["vnet"], dst_vnet):
            ok = cfg["peerings"][spoke]["use_remote_gateways"]
            detail = f"ExpressRoute lands in vnet-hub; {spoke} peering use_remote_gateways = {str(ok).lower()}"
        else:
            ok, detail = False, f"{sub['vnet']} and {dst_vnet} are both peered to the hub only; peering is not transitive"
        if not hop("Route", ok, detail):
            return done()
    else:
        hop("Route", True, f"local routing inside {dst_vnet}")

    nsg = SUBNETS[dst_subnet]["nsg"]
    if nsg:
        ok, name, prio = nsg_verdict(cfg["nsgs"][nsg], "Inbound", src_ip, dst_ip, port)
        hop("Destination NSG", ok, f"{nsg} inbound: {name} (priority {prio}) on port {port}")
    return done()
