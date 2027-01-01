"""The three ways to tell which copy is the extra one.

A rule sees only what a person could see on the server: the network of each copy, whether apps are
asking it, and when it started. No file says which copy is extra.
"""

OLDER = "older"
SAME_NAME = "same-name"
IDLE = "idle-same-network"
RULES = (OLDER, SAME_NAME, IDLE)


def _groups(copies, key):
    groups = {}
    for copy in copies:
        groups.setdefault(key(copy), []).append(copy)
    return [sorted(group, key=lambda c: c["started"]) for group in groups.values() if len(group) > 1]


def pick(copies, rule):
    """The running copies the rule would stop."""
    if rule == OLDER:
        return [c for group in _groups(copies, lambda c: c["service"]) for c in group[:-1]]
    if rule == SAME_NAME:
        return [c for group in _groups(copies, lambda c: c["service"]) for c in group[1:]]
    if rule == IDLE:
        extra = []
        for group in _groups(copies, lambda c: (c["service"], c["network"])):
            # When nothing is asked, or everything is, the server does not say which copy is extra.
            if any(c["asked_lately"] for c in group):
                extra += [c for c in group if not c["asked_lately"]]
        return extra
    raise ValueError(f"unknown rule: {rule}")


def extra_copies(seen, rule):
    """One plan entry for each copy to stop, and for data a stopped copy left behind."""
    server_dir = seen["server_dir"]
    victims = pick(seen["copies"], rule)
    staying = [c for c in seen["copies"] if c not in victims and c.get("data")]

    def keeper(service, network):
        same = [c for c in staying if c["service"] == service]
        return next((c for c in same if c["network"] == network), same[0] if same else None)

    def entry(project, service, network, data, kept, running, dark):
        files = [f["file"] for f in seen["folders"] if f["project"] in (project, kept["project"])]
        return {"server_dir": server_dir, "project": project, "service": service, "network": network,
                "data": data, "keep": kept["project"], "kept_data": kept["data"], "running": running,
                "dark": dark, "compose_file": files[0] if files else None}

    plan = []
    for copy in victims:
        kept = keeper(copy["service"], copy["network"])
        if kept is None:
            continue
        served = any(c["network"] == copy["network"] and c["asked_lately"] for c in staying)
        plan.append(entry(copy["project"], copy["service"], copy["network"], copy.get("data"), kept, True,
                          bool(copy["asked_lately"]) and not served))
    # Data with no program, on a network that a running copy serves: a run broke off after the stop,
    # or an earlier run kept the folder. It is compared again.
    running_projects = {c["project"] for c in seen["copies"]}
    for folder in seen["data"]:
        if folder["project"] in running_projects:
            continue
        kept = next((c for c in staying if folder["network"] in (None, c["network"])), None)
        if kept is not None:
            plan.append(entry(folder["project"], kept["service"], folder["network"], folder["path"], kept,
                              False, False))
    return plan


class FilterModule:
    def filters(self):
        return {"extra_copies": extra_copies}
