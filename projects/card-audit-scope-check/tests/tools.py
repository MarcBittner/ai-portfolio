"""Small edits of the records, in Azure's own shapes, so that each trap can be shown in both halves."""


def system(files, name):
    return next(s for s in files["inventory.json"]["systems"] if s["name"] == name)


def ip(files, name):
    return system(files, name)["privateIPAddress"] or name


def add_flow(files, source, destination, port, state="E"):
    line = f"1796300000000,{ip(files, source)},{ip(files, destination)},50000,{port},6,I,{state},NX,1,100,1,100"
    files["flow_logs.json"]["records"].append({"flowLogVersion": 4, "flowRecords": {"flows": [{"flowGroups": [{"rule": "x", "flowTuples": [line]}]}]}})


def drop_flows(files, source=None, destination=None):
    a = ip(files, source) if source else None
    b = ip(files, destination) if destination else None
    for record in files["flow_logs.json"]["records"]:
        for flow in record["flowRecords"]["flows"]:
            for group in flow["flowGroups"]:
                group["flowTuples"] = [t for t in group["flowTuples"] if not ((a is None or t.split(",")[1] == a) and (b is None or t.split(",")[2] == b))]


def nsg(files, name):
    return next(g for g in files["network_rules.json"]["networkSecurityGroups"] if g["name"] == name)["securityRules"]


def add_rule(files, group, priority, access, source, destination, port="*", name="TestRule"):
    nsg(files, group).append(
        {
            "name": name,
            "priority": priority,
            "direction": "Inbound",
            "access": access,
            "protocol": "*",
            "sourcePortRange": "*",
            "sourceAddressPrefix": source if source in ("*", "VirtualNetwork") or "/" in source else ip(files, source) + "/32",
            "destinationAddressPrefix": destination if destination in ("*", "VirtualNetwork") or "/" in destination else ip(files, destination) + "/32",
            "destinationPortRange": str(port),
        }
    )


def drop_rule(files, group, name):
    rules = nsg(files, group)
    rules[:] = [r for r in rules if r["name"] != name]


def texts(files, store):
    return [e for e in files["text_export.json"]["entries"] if e["store"] == store]


def add_text(files, store, text, typed_on=None):
    files["text_export.json"]["entries"].append({"id": f"x-{len(files['text_export.json']['entries'])}", "store": store, "field": "note", "written": "2026-12-01", "typedOn": typed_on, "text": text})


def drop_texts(files, store):
    files["text_export.json"]["entries"] = [e for e in files["text_export.json"]["entries"] if e["store"] != store]


def assignment(files, principal):
    return next(a for a in files["role_assignments.json"]["roleAssignments"] if a["principalId"] == principal)
