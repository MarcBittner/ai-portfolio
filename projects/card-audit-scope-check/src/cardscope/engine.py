"""Puts every system of the list into one of three groups, with the record that shows why.

1 holds or handles card numbers, or stands in the same subnet as such a system.
2 can reach those, or could weaken them.
3 outside: nothing of 1 or 2 holds.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from . import notes
from .network import OPEN_STATES, REMOTE_PORTS, Network, flows
from .records import TODAY

PROXY_TYPES = ("Microsoft.Network/applicationGateways", "Microsoft.Network/bastionHosts")


@dataclass
class Result:
    group: dict = field(default_factory=dict)
    reason: dict = field(default_factory=dict)
    person: list = field(default_factory=list)
    unlisted: list = field(default_factory=list)
    holds: dict = field(default_factory=dict)  # systems whose own stored text holds card numbers
    lines: int = 0


def _proof(file, data, *path):
    value = data[file]
    for step in path:
        value = value[step]
    return {"file": file, "path": list(path), "value": value}


def scan_texts(files):
    return [(i, entry, notes.find(entry["text"])) for i, entry in enumerate(files["text_export.json"]["entries"])]


def evaluate(files, as_of=TODAY):
    inv = files["inventory.json"]
    net = Network(files)
    systems = net.systems
    label = {n: s["label"] for n, s in systems.items()}
    running = {n for n, s in systems.items() if s["powerState"] == "running"}
    by_ip = {s["privateIPAddress"]: n for n, s in systems.items() if s["privateIPAddress"]}
    result = Result(holds={})

    # ---- the flow logs ----
    observed, seen, unlisted = {}, {n: [0, 0] for n in systems}, {}
    for line in flows(files):
        result.lines += 1
        is_open = line["state"] in OPEN_STATES
        ends = []
        for address in (line["source"], line["destination"]):
            name = by_ip.get(address)
            if name:
                seen[name][0] += 1
                seen[name][1] += line["state"] == "D"
            elif net.in_any_vnet(address):
                unlisted.setdefault(address, []).append(line)
            ends.append(name)
        if is_open and ends[0] and ends[1]:
            observed.setdefault((ends[0], ends[1]), {}).setdefault(int(line["destinationPort"]), line)

    # ---- who holds or handles card numbers ----
    first = {}  # name -> (text, proof)

    def put(name, text, proof):
        if name in systems:
            first.setdefault(name, (text, proof))

    texts = scan_texts(files)
    stored = {}
    for i, entry, found in texts:
        for f in found:
            if f["verdict"] == "card":
                stored.setdefault(entry["store"], i)
    stores = {s["system"]: s for s in files["text_export.json"]["stores"]}
    for name, i in stored.items():
        result.holds[name] = True
        what = stores.get(name, {}).get("name", "text kept in it")
        put(name, f"Holds card numbers: {what}.", _proof("text_export.json", files, "entries", i))
    for i, entry, found in texts:
        if entry.get("typedOn") in running and any(f["verdict"] == "card" for f in found):
            put(entry["typedOn"], "Card numbers are typed on it.", _proof("text_export.json", files, "entries", i))
    for name, i in stored.items():
        shown_by = stores.get(name, {}).get("shownBy")
        if shown_by in running:
            put(shown_by, f"Shows the {label[name].lower()} with its card numbers to the people who use it.", _proof("text_export.json", files, "entries", i))
    for i, item in enumerate(inv["backupItems"]):
        vault, source = item["vault"], item["protectedItem"]
        until = None
        if item.get("lastRecoveryPointWithNumbers"):
            until = date.fromisoformat(item["lastRecoveryPointWithNumbers"]) + timedelta(days=item["retentionDays"])
        if source in stored or (until and until > date.fromisoformat(as_of)):
            result.holds[vault] = True
            text = f"Keeps {item['retentionDays']} days of backups of the {label[source].lower()}, which hold card numbers."
            put(vault, text, _proof("inventory.json", files, "backupItems", i))
    for i, name in enumerate(files["drawing.json"]["systems"]):
        if name in running:
            put(name, "Handles card numbers, as the engineers drew it.", _proof("drawing.json", files, "systems", i))

    # ---- the same subnet ----
    mates = {}
    for name in first:
        subnet = systems[name]["subnet"]
        if subnet:
            mates.setdefault(subnet, name)
    for i, s in enumerate(inv["systems"]):
        name = s["name"]
        if name in running and name not in first and s["subnet"] in mates:
            other = mates[s["subnet"]]
            index = next(k for k, o in enumerate(inv["systems"]) if o["name"] == other)
            first[name] = (f"Stands in the same subnet ({s['subnet']}) as the {label[other].lower()}, so the two can see each other.", _proof("inventory.json", files, "systems", index))
    for name, (text, proof) in first.items():
        result.group[name] = 1
        result.reason[name] = {"text": text, "proof": proof}

    second = {}

    def add(name, text, proof):
        if name in systems and name not in first and name not in second and name in running:
            second[name] = (text, proof)
            return True
        return False

    def link(a, b, ports=None):
        """A connection a can open to b: a log line that was not denied, else a rule that would allow it."""
        seen_ports = observed.get((a, b), {})
        for port, line in sorted(seen_ports.items()):
            if ports is None or port in ports:
                return "seen", port, line["proof"]
        rule = net.allowed(a, b, ports)
        if rule:
            return "rule", rule[0], rule[2], rule[1]
        return None

    # ---- connections with a card system, in either direction ----
    targets = [t for t in first if t in running]
    for name in systems:
        if name in first or name not in running:
            continue
        links = [(way, t, link(name, t) if way == "to" else link(t, name)) for t in targets for way in ("to", "from")]
        links = [x for x in links if x[2]]
        if not links:
            continue
        way, target, how = next((x for x in links if x[2][0] == "seen"), links[0])
        a, b = (label[name], label[target]) if way == "to" else (label[target], label[name])
        if how[0] == "seen":
            text = f"{a} connected to {b.lower()} on port {how[1]}."
        else:
            port = "a port" if how[1] == 64999 else f"port {how[1]}"
            text = f"No log line, but the rules would let {a.lower()} reach {b.lower()} on {port} ({how[3]})."
        add(name, text, how[2])

    # ---- services the card systems lean on ----
    card_subnets = {systems[n]["subnet"] for n in first if systems[n]["subnet"]}
    for i, v in enumerate(inv["virtualNetworks"]):
        if any(net.subnets[s]["virtualNetwork"] == v["name"] for s in card_subnets):
            for address in v["dnsServers"]:
                add(by_ip.get(address), "Name server of the network the card systems are in: it could send them to the wrong place.", _proof("inventory.json", files, "virtualNetworks", i))
    route_of = {s["routeTable"]: s["name"] for s in inv["subnets"] if s["routeTable"]}
    for i, table in enumerate(inv["routeTables"]):
        if route_of.get(table["name"]) in card_subnets:
            for route in table["routes"]:
                add(by_ip.get(route.get("nextHopIpAddress")), "Traffic leaving a card subnet is routed through it (firewall).", _proof("inventory.json", files, "routeTables", i))
    for i, d in enumerate(inv["diagnosticSettings"]):
        if d["resource"] in first:
            add(d["workspace"], f"Keeps the logs of the {label[d['resource']].lower()}: it could hide what happened there.", _proof("inventory.json", files, "diagnosticSettings", i))
    for i, d in enumerate(inv["signInSettings"]):
        if d["resource"] in first:
            add(d["identityProvider"], f"Signs people in to the {label[d['resource']].lower()}: whoever changes it can let themselves in.", _proof("inventory.json", files, "signInSettings", i))

    # ---- rights, which never show in a flow log ----
    rights = files["role_assignments.json"]
    writes = {r["roleName"] for r in rights["roleDefinitions"] if any(not a.endswith("/read") for a in r["actions"])}
    holders = {}
    for s in inv["systems"]:
        if s["identity"]:
            holders.setdefault(s["identity"]["principalId"], []).append(s["name"])
    for connection in files["service_connections.json"]["serviceConnections"]:
        if connection["allPipelines"] or connection["authorizedPipelines"]:
            holders.setdefault(connection["servicePrincipalId"], []).append(connection["usedBy"])
    for g in rights["groups"]:
        for member in g["members"]:
            holders.setdefault(g["principalId"], []).extend(holders.get(member, []))
    active = [
        (i, a)
        for i, a in enumerate(rights["roleAssignments"])
        if a["roleDefinitionName"] in writes and (not a.get("endDateTime") or a["endDateTime"] >= as_of)
    ]

    def covers(scope, name):
        rid = systems[name]["id"].lower()
        return rid == scope.lower() or rid.startswith(scope.lower() + "/")

    def scope_words(scope):
        parts = scope.split("/")
        if len(parts) == 3:
            return "the whole subscription"
        return f"resource group {parts[4]}" if len(parts) == 5 else parts[-1]

    def rights_over(targets_):
        for i, a in active:
            hit = next((t for t in targets_ if covers(a["scope"], t)), None)
            if hit:
                for holder in holders.get(a["principalId"], []):
                    yield holder, hit, a, _proof("role_assignments.json", files, "roleAssignments", i)

    changers = set()  # systems whose own rights let them change a card system
    for holder, hit, a, proof in rights_over(list(first)):
        changers.add(holder)
        add(holder, f"Holds the role {a['roleDefinitionName']} on {scope_words(a['scope'])}, so it could change the {label[hit].lower()}.", proof)

    # ---- through another system: only if the one in the middle passes access on ----
    grew = True
    while grew:
        grew = False
        for middle in [m for m in second]:
            into = next((link(middle, t, REMOTE_PORTS) for t in targets if link(middle, t, REMOTE_PORTS)), None)
            proxy = systems[middle]["type"] in PROXY_TYPES
            if not (into or proxy or middle in changers):
                continue
            for name in systems:
                if name == middle or name in first or name in second or name not in running:
                    continue
                how = link(name, middle, None if (proxy or middle in changers) else REMOTE_PORTS)
                if how:
                    what = "a remote session to" if how[1] in REMOTE_PORTS else "a connection to"
                    said = "opened" if how[0] == "seen" else "would be allowed by the rules to open"
                    grew = add(name, f"It {said} {what} the {label[middle].lower()}, which passes access on to card systems.", how[2]) or grew
            for holder, _, a, proof in rights_over([middle]):
                grew = add(holder, f"Holds the role {a['roleDefinitionName']} over the {label[middle].lower()}, which passes access on to card systems.", proof) or grew

    for name, (text, proof) in second.items():
        result.group[name] = 2
        result.reason[name] = {"text": text, "proof": proof}

    # ---- outside: say what was looked at, and what must be proven ----
    for name, s in systems.items():
        if name in result.group:
            continue
        total, denied = seen[name]
        looked = [f"{total} log lines from or to it, {denied} of them denied" if total else "no log line from or to it", "no open connection with a card system", "no rule that would allow one", "no role that could change one", "not in a card subnet"]
        control = None
        if s["powerState"] != "running":
            looked = [f"switched off since {s['powerStateSince']}", "its text holds no card number"]
            control = "To be proven: it stays off, or it is deleted."
        else:
            middle = next((b for (a, b) in observed if a == name and b in second), None)
            if middle:
                control = f"To be proven: the {label[middle].lower()} passes nothing on from here: no remote session, no run command and no rights on card systems by that way."
        result.group[name] = 3
        result.reason[name] = {"text": "Outside.", "looked_at": "; ".join(looked) + ".", "control": control or ""}

    # ---- what a person has to look at ----
    asked = {}
    for _, entry, found in texts:
        for f in found:
            if f["verdict"] == "ask":
                asked.setdefault(entry["store"], []).append(f)
    for store, found in asked.items():
        result.person.append(
            {
                "system": store,
                "what": f"{label.get(store, store)}: {len(found)} number{'s' if len(found) > 1 else ''} ending {', '.join(f['last4'] for f in found)}. {found[0]['why']}",
                "settle": "Someone who knows the text says whether it is a card. If it is, this system holds card numbers.",
            }
        )
    for address, lines in sorted(unlisted.items()):
        open_to = sorted({label[by_ip[x["destination"]]] for x in lines if x["state"] in OPEN_STATES and x["destination"] in by_ip})
        result.unlisted.append({"address": address, "lines": len(lines), "reaches": open_to})
        result.person.append(
            {
                "system": None,
                "what": f"Address {address} is in {len(lines)} log lines and on no list of systems" + (f". It reached: {', '.join(open_to).lower()}." if open_to else "."),
                "settle": "Infrastructure names the machine and its owner, then it is added to the list and checked like the others.",
            }
        )
    return result
