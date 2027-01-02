"""Reads the network rules as Azure applies them, and the flow logs."""

import datetime as dt
import ipaddress

OPEN_STATES = {"B", "C", "E"}
REMOTE_PORTS = (22, 3389)
FLOW_FIELDS = ("time", "source", "destination", "sourcePort", "destinationPort", "protocol", "direction", "state", "encryption", "packetsSent", "bytesSent", "packetsReceived", "bytesReceived")


def flows(files):
    """Every flow tuple with the path to it. Only version 4 of the virtual network flow log is read."""
    for i, record in enumerate(files["flow_logs.json"]["records"]):
        if record["flowLogVersion"] != 4:
            raise ValueError(f"flow log version {record['flowLogVersion']} is not read; only version 4")
        for f, flow in enumerate(record["flowRecords"]["flows"]):
            for g, group in enumerate(flow["flowGroups"]):
                for t, line in enumerate(group["flowTuples"]):
                    tuple_ = dict(zip(FLOW_FIELDS, line.split(","), strict=True))
                    tuple_["proof"] = {"file": "flow_logs.json", "path": ["records", i, "flowRecords", "flows", f, "flowGroups", g, "flowTuples", t], "value": line}
                    yield tuple_


def when(ms):
    return dt.datetime.fromtimestamp(int(ms) / 1000, tz=dt.UTC).strftime("%b %-d, %Y %H:%M UTC")


DEFAULTS = {
    "Inbound": [(65000, "AllowVnetInBound", "Allow", "VirtualNetwork", "VirtualNetwork"), (65500, "DenyAllInBound", "Deny", "*", "*")],
    "Outbound": [(65000, "AllowVnetOutBound", "Allow", "VirtualNetwork", "VirtualNetwork"), (65001, "AllowInternetOutBound", "Allow", "*", "Internet"), (65500, "DenyAllOutBound", "Deny", "*", "*")],
}


class Network:
    def __init__(self, files):
        inv = files["inventory.json"]
        self.vnets = {v["name"]: v for v in inv["virtualNetworks"]}
        self.subnets = {s["name"]: s for s in inv["subnets"]}
        self.nics = {n["privateIPAddress"]: n["networkSecurityGroup"] for n in inv["networkInterfaces"]}
        self.groups = {g["name"]: (i, g["securityRules"]) for i, g in enumerate(files["network_rules.json"]["networkSecurityGroups"])}
        self.systems = {s["name"]: s for s in inv["systems"]}
        self._nets = {}
        ports = {443, 22, 3389, 64999}  # 64999 stands for "any other port"
        for _, rules in self.groups.values():
            for rule in rules:
                for text in rule.get("destinationPortRanges", [rule.get("destinationPortRange", "*")]):
                    if text != "*":
                        ports.add(int(text.split("-")[0]))
        self.ports = sorted(ports)
        self._cache = {}

    def _net(self, text):
        if text not in self._nets:
            self._nets[text] = ipaddress.ip_network(text, strict=False)
        return self._nets[text]

    def in_any_vnet(self, address):
        ip = ipaddress.ip_address(address)
        return any(ip in self._net(v["addressSpace"]) for v in self.vnets.values())

    def _matches(self, prefix, address, vnet):
        if prefix == "*":
            return True
        ip = ipaddress.ip_address(address)
        if prefix == "VirtualNetwork":  # the own network and every network peered with it
            names = [vnet, *self.vnets[vnet]["peerings"]]
            return any(ip in self._net(self.vnets[n]["addressSpace"]) for n in names)
        if prefix == "Internet":
            return not self.in_any_vnet(address)
        return ip in self._net(prefix)

    def _rule_matches(self, rule, source, destination, port, vnet):
        sources = rule.get("sourceAddressPrefixes") or [rule.get("sourceAddressPrefix", "*")]
        destinations = rule.get("destinationAddressPrefixes") or [rule.get("destinationAddressPrefix", "*")]
        ranges = rule.get("destinationPortRanges") or [rule.get("destinationPortRange", "*")]
        port_ok = any(r == "*" or int(r.split("-")[0]) <= port <= int(r.split("-")[-1]) for r in ranges)
        return port_ok and any(self._matches(p, source, vnet) for p in sources) and any(self._matches(p, destination, vnet) for p in destinations)

    def _decide(self, group, direction, source, destination, port, vnet):
        """First match in the order of the priority number decides."""
        index, rules = self.groups[group]
        for position, rule in sorted(enumerate(rules), key=lambda item: item[1]["priority"]):
            if rule["direction"] == direction and self._rule_matches(rule, source, destination, port, vnet):
                return rule["access"] == "Allow", rule["name"], {"file": "network_rules.json", "path": ["networkSecurityGroups", index, "securityRules", position], "value": rule}
        for _, name, access, src, dst in DEFAULTS[direction]:
            if self._matches(src, source, vnet) and self._matches(dst, destination, vnet):
                return access == "Allow", "default rule 65000 " + name if access == "Allow" else name, {"file": "network_rules.json", "path": ["networkSecurityGroups", index], "value": {"name": group, "securityRules": rules}}
        raise AssertionError("the default rules end in a deny")

    def _groups_of(self, system):
        found = []
        subnet = self.subnets[system["subnet"]]
        if subnet["networkSecurityGroup"]:
            found.append(subnet["networkSecurityGroup"])
        if system["privateIPAddress"] in self.nics:
            found.append(self.nics[system["privateIPAddress"]])
        return found

    def allowed(self, source, destination, ports=None):
        """(port, rule name, proof) of the first port the rules leave open from source to destination, or None."""
        key = (source, destination, ports)
        if key in self._cache:
            return self._cache[key]
        a, b = self.systems[source], self.systems[destination]
        answer = None
        if a["subnet"] and b["subnet"]:
            src, dst = a["privateIPAddress"], b["privateIPAddress"]
            for port in ports or self.ports:
                decisions = [self._decide(g, "Outbound", src, dst, port, self.subnets[a["subnet"]]["virtualNetwork"]) for g in self._groups_of(a)]
                decisions += [self._decide(g, "Inbound", src, dst, port, self.subnets[b["subnet"]]["virtualNetwork"]) for g in self._groups_of(b)]
                if all(d[0] for d in decisions):
                    inbound = [d for d in decisions[len(self._groups_of(a)) :]]
                    if inbound:
                        answer = (port, inbound[0][1], inbound[0][2])
                    else:
                        index = next(i for i, s in enumerate(self.subnets) if s == b["subnet"])
                        answer = (port, "no network rules on that subnet", {"file": "inventory.json", "path": ["subnets", index], "value": self.subnets[b["subnet"]]})
                    break
        self._cache[key] = answer
        return answer
