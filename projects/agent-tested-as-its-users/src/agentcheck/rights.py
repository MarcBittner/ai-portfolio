"""Who may do what, computed the way Dataverse publishes it: every grant adds, none takes away."""

from . import data

SECURED = ("creditlimit", "new_privatephone")


def _below(units, unit, top):
    while unit:
        if unit == top:
            return True
        unit = units[unit]["parent"]
    return False


def _teams(world, person):
    return [key for key, team in world["teams"].items() if person in team["members"]]


def _grants(world, person, table, right):
    """(depth, business unit the depth counts from) for each role the person holds, directly or through a team."""
    held = [(role, world["people"][person]["unit"]) for role in world["people"][person]["roles"]]
    for key in _teams(world, person):
        held += [(role, world["teams"][key]["unit"]) for role in world["teams"][key]["roles"]]
    grants = []
    for role, unit in held:
        depth = world["roles"][role].get(table, {}).get(right)
        if depth:
            grants.append((depth, unit))
    return grants


def has_privilege(person, table, right, world=None):
    return bool(_grants(world or data.load("world"), person, table, right))


def may(person, table, right, owner, account=None, world=None):
    """May this person read or write a row owned by `owner`? `account` is set for customer rows, which can be shared."""
    world = world or data.load("world")
    grants = _grants(world, person, table, right)
    if not grants:
        return False
    if owner == person:
        return True
    unit = world["people"][owner]["unit"]
    for depth, base in grants:
        if depth == "org" or (depth == "unit" and unit == base):
            return True
        if depth == "deep" and _below(world["units"], unit, base):
            return True
    if table != "account":
        return False
    # Sharing only widens a privilege the person already holds; an ended share is gone.
    principals = {person, *_teams(world, person)}
    return any(s["account"] == account and s["to"] in principals and right in s["rights"] and not s["ended"]
               for s in world["shares"])


def column(person, name, right, world=None):
    """Secured columns need a column profile on top of the row right, for read and for update separately."""
    world = world or data.load("world")
    if name not in SECURED or world["people"][person].get("sees_all_columns"):
        return True
    principals = {person, *_teams(world, person)}
    return any(right in p["columns"].get(name, []) and principals & set(p["members"])
               for p in world["column_profiles"].values())


def may_change(identities, account, name, world=None):
    """True only if every identity may write the row and the column: a service account acting for a person."""
    world = world or data.load("world")
    owner = world["accounts"][account]["owner"]
    return all(may(who, "account", "write", owner, account, world) and column(who, name, "update", world)
               for who in identities)


def approver(asker, account, name, world=None):
    """The desk lead of the record's unit, then the head: never the asker, never somebody who may not write it."""
    world = world or data.load("world")
    unit = world["people"][world["accounts"][account]["owner"]]["unit"]
    for who in (world["units"][unit]["lead"], world["head"]):
        if who != asker and may_change([who], account, name, world):
            return who
    return None
