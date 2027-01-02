"""Turns a short description of a made-up firm into records in the shapes Azure gives.

python specs/build.py <spec.py> ...   writes src/cardscope/data/<id>/*.json

The right answers are part of each spec and are written by hand. Nothing here decides a group.
"""

import datetime as dt
import hashlib
import ipaddress
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SUB = "sub-main"
FIRST_DAY = dt.datetime(2026, 12, 4, tzinfo=dt.UTC)
DAYS = 30


def luhn_complete(body):
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return body + str((10 - total % 10) % 10)


def made_up_card(seed):
    """A number of the invented brand 999999, with a right check digit."""
    digits = str(int(hashlib.sha256(seed.encode()).hexdigest(), 16))[:9]
    return luhn_complete("999999" + digits)


def spaced(number, sep=" "):
    return sep.join(number[i : i + 4] for i in range(0, len(number), 4))


def fill(text):
    """{card:x} plain, {spaced:x}, {dashed:x} and {split:x} (over two lines) made-up numbers."""
    while "{" in text:
        start = text.index("{")
        end = text.index("}", start)
        kind, seed = text[start + 1 : end].split(":")
        number = made_up_card(seed)
        shown = {"card": number, "spaced": spaced(number), "dashed": spaced(number, "-"), "split": number[:8] + "\n" + number[8:], "last4": number[-4:]}[kind]
        text = text[:start] + shown + text[end + 1 :]
    return text


def hexid(*parts, n=12):
    return hashlib.sha256("/".join(parts).encode()).hexdigest()[:n]


def guid(*parts):
    h = "".join(c if not c.isdigit() else "abcdefghij"[int(c)] for c in hexid(*parts, n=32))
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def build(spec):
    subnets = spec["subnets"]
    systems, ips = [], {}
    for name, label, rg, subnet, host, *rest in spec["systems"]:
        opts = rest[0] if rest else {}
        ip = None
        if subnet:
            net = ipaddress.ip_network(subnets[subnet]["prefix"])
            ip = str(net.network_address + host)
            ips[name] = ip
        kind = opts.get("type") or ("Microsoft.Compute/virtualMachines" if subnet else "Microsoft.Resources/service")
        systems.append(
            {
                "name": name,
                "label": label,
                "id": f"/subscriptions/{SUB}/resourceGroups/{rg}/providers/{kind}/{name}",
                "type": kind,
                "resourceGroup": rg,
                "subnet": subnet,
                "privateIPAddress": ip,
                "powerState": opts.get("power", "running"),
                "powerStateSince": opts.get("since"),
                "identity": {"principalId": "mi-" + name} if opts.get("identity") else None,
            }
        )

    def address(token):
        if token.startswith("system:"):
            return ips[token[7:]] + "/32"
        if token.startswith("subnet:"):
            return subnets[token[7:]]["prefix"]
        return token

    def rule(r):
        priority, name, access, direction, source, destination, port = r
        src = [address(t) for t in source.split(",")]
        dst = [address(t) for t in destination.split(",")]
        out = {"name": name, "priority": priority, "direction": direction, "access": access, "protocol": "*", "sourcePortRange": "*"}
        out.update({"sourceAddressPrefix": src[0]} if len(src) == 1 else {"sourceAddressPrefixes": src})
        out.update({"destinationAddressPrefix": dst[0]} if len(dst) == 1 else {"destinationAddressPrefixes": dst})
        out["destinationPortRange"] = str(port)
        return out

    groups, subnet_out = [], []
    for sname, s in subnets.items():
        nsg = None
        if s.get("rules") is not None:
            nsg = "nsg-" + sname.removeprefix("snet-")
            groups.append({"name": nsg, "securityRules": [rule(r) for r in s["rules"]]})
        subnet_out.append({"name": sname, "virtualNetwork": s["vnet"], "addressPrefix": s["prefix"], "networkSecurityGroup": nsg, "routeTable": "rt-" + sname.removeprefix("snet-") if s.get("route_to") else None})
    nics = []
    for name, rules in spec.get("nics", {}).items():
        groups.append({"name": "nsg-nic-" + name, "securityRules": [rule(r) for r in rules]})
        nics.append({"system": name, "privateIPAddress": ips[name], "networkSecurityGroup": "nsg-nic-" + name})

    inventory = {
        "exportedOn": "2027-01-03",
        "virtualNetworks": [{"name": n, "addressSpace": v["space"], "peerings": v.get("peers", []), "dnsServers": v.get("dns", [])} for n, v in spec["vnets"].items()],
        "subnets": subnet_out,
        "networkInterfaces": nics,
        "routeTables": [
            {"name": "rt-" + n.removeprefix("snet-"), "routes": [{"name": "default", "addressPrefix": "0.0.0.0/0", "nextHopType": "VirtualAppliance", "nextHopIpAddress": ips.get(s["route_to"], s["route_to"])}]}
            for n, s in subnets.items()
            if s.get("route_to")
        ],
        "systems": systems,
        "outsideServices": spec.get("external", []),
        "diagnosticSettings": [{"resource": r, "workspace": w} for w, rs in spec.get("diagnostics", {}).items() for r in rs],
        "signInSettings": [{"resource": r, "identityProvider": p} for p, rs in spec.get("signin", {}).items() for r in rs],
        "backupItems": spec.get("backups", []),
    }

    rgs = {s["name"]: s["resourceGroup"] for s in systems}
    ids = {s["name"]: s["id"] for s in systems}

    def scope(token):
        if token == "subscription":
            return f"/subscriptions/{SUB}"
        if token.startswith("rg-"):
            return f"/subscriptions/{SUB}/resourceGroups/{token}"
        return ids[token]

    assignments = []
    for principal, role, where, *rest in spec.get("roles", []):
        kind = "Group" if principal.startswith("grp-") else "ServicePrincipal"
        a = {"id": "ra-" + hexid(spec["id"], principal, role, where), "principalId": principal, "principalType": kind, "roleDefinitionName": role, "scope": scope(where), "createdOn": "2025-03-11", "endDateTime": None}
        a.update(rest[0] if rest else {})
        assignments.append(a)
    roles = {
        "roleDefinitions": [
            {"roleName": "Owner", "actions": ["*"]},
            {"roleName": "Contributor", "actions": ["*"]},
            {"roleName": "Network Contributor", "actions": ["Microsoft.Network/*"]},
            {"roleName": "Virtual Machine Contributor", "actions": ["Microsoft.Compute/virtualMachines/*"]},
            {"roleName": "Reader", "actions": ["*/read"]},
            {"roleName": "Monitoring Reader", "actions": ["*/read"]},
        ],
        "roleAssignments": assignments,
        "groups": [{"principalId": g, "members": m} for g, m in spec.get("groups", {}).items()],
    }
    connections = {
        "serviceConnections": [
            {"name": c["name"], "type": "azurerm", "usedBy": c["system"], "servicePrincipalId": c["principal"], "isShared": False, "allPipelines": c.get("all", False), "authorizedPipelines": c.get("pipelines", [])}
            for c in spec.get("connections", [])
        ]
    }

    # Flow logs: one record per network interface and day, tuples grouped by the rule that decided.
    by_record = {}
    for n, (source, destination, port, state, count, *rest) in enumerate(spec["flows"]):
        src = ips.get(source, source)
        dst = ips.get(destination, destination)
        reporter, direction = (destination, "I") if destination in ips else (source, "O")
        rule_name = "DenyTheRest" if state == "D" else "Allow"
        for i in range(count):
            day = (n + i * 7) % DAYS
            when = FIRST_DAY + dt.timedelta(days=day, seconds=(n * 977 + i * 4271) % 86400)
            ms = int(when.timestamp() * 1000)
            used = (0, 0, 0, 0) if state in ("B", "D") else (9 + i % 7, 1200 + 13 * i, 8 + i % 5, 2400 + 17 * i)
            line = f"{ms},{src},{dst},{49152 + (n * 131 + i) % 16000},{port},6,{direction},{state},NX,{used[0]},{used[1]},{used[2]},{used[3]}"
            by_record.setdefault((day, reporter), {}).setdefault(rule_name, []).append(line)
    records = []
    for (day, reporter), rules_ in sorted(by_record.items()):
        when = FIRST_DAY + dt.timedelta(days=day, hours=23)
        records.append(
            {
                "time": when.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "flowLogGUID": guid(spec["id"], "flowlog"),
                "macAddress": "02" + hexid(spec["id"], reporter, n=10).upper(),
                "category": "FlowLogFlowEvent",
                "flowLogVersion": 4,
                "flowLogResourceID": f"/SUBSCRIPTIONS/{SUB.upper()}/RESOURCEGROUPS/NETWORKWATCHERRG/PROVIDERS/MICROSOFT.NETWORK/NETWORKWATCHERS/NW/FLOWLOGS/VNET-FLOWLOG",
                "targetResourceID": f"/subscriptions/{SUB}/resourceGroups/{rgs.get(reporter, 'rg-network')}",
                "operationName": "FlowLogFlowEvent",
                "flowRecords": {
                    "flows": [{"aclID": guid(spec["id"], "acl", reporter), "flowGroups": [{"rule": r, "flowTuples": sorted(t)} for r, t in sorted(rules_.items())]}]
                },
            }
        )

    entries = []
    for i, e in enumerate(spec.get("texts", [])):
        entry = {"id": f"t-{i + 1:03d}", "store": e["store"], "field": e.get("field", "note"), "written": e.get("written", "2026-11-16"), "typedOn": e.get("typedOn"), "text": fill(e["text"])}
        entries.append(entry)
    text_export = {"exportedOn": "2027-01-03", "stores": spec.get("stores", []), "entries": entries}

    return {
        "inventory.json": inventory,
        "network_rules.json": {"networkSecurityGroups": groups},
        "flow_logs.json": {"records": records},
        "role_assignments.json": roles,
        "service_connections.json": connections,
        "text_export.json": text_export,
        "drawing.json": {"title": "Card data systems, as the engineers drew them", "dated": "2026-09-14", "systems": spec["drawing"]},
        "answers.json": {"systems": {k: {"group": g, "why": w} for k, (g, w) in spec["answers"].items()}},
    }


def main(paths):
    for path in paths:
        scope = {}
        exec(compile(pathlib.Path(path).read_text(), path, "exec"), scope)  # our own spec files only
        spec = scope["SPEC"]
        names = [s[0] for s in spec["systems"]]
        assert sorted(names) == sorted(spec["answers"]), f"{path}: every system needs one answer"
        out = ROOT / "src" / "cardscope" / "data" / spec["id"]
        out.mkdir(parents=True, exist_ok=True)
        for filename, content in build(spec).items():
            (out / filename).write_text(json.dumps(content, indent=1) + "\n")
        print(spec["id"], len(names), "systems")


if __name__ == "__main__":
    main(sys.argv[1:])
