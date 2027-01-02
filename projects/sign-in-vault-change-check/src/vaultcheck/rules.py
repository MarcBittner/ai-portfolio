"""The two questions: can a stranger get in, and can each of our own services still get in."""

import re

from .facts import (
    ID_BY_ROLE,
    ROLE_GIVERS,
    UNKNOWN,
    ZONE_NAME,
    anyone,
    covers,
    network_of,
    same,
)

YES, NO = "yes", "no"
DATA_ROLES = {
    "read_secret": ("Key Vault Secrets User", "Key Vault Secrets Officer", "Key Vault Administrator"),
    "sign": ("Key Vault Crypto User", "Key Vault Crypto Officer", "Key Vault Administrator"),
    "create_certificate": ("Key Vault Certificates Officer", "Key Vault Administrator"),
}
_CLAUSE = (
    r"\(\(!\(ActionMatches\{'Microsoft\.Authorization/roleAssignments/(write|delete)'\}\)\) OR "
    r"\((?:@Request|@Resource)\[Microsoft\.Authorization/roleAssignments:RoleDefinitionId\] "
    r"ForAnyOfAnyValues:GuidEquals \{([0-9a-fA-F, -]+)\}\)\)"
)
_CONDITION = re.compile(rf"{_CLAUSE}(?: AND {_CLAUSE})?")
EVERY_ROLE = None


def may_hand_out(condition):
    """The role ids a condition lets its holder assign: EVERY_ROLE, a set, or UNKNOWN."""
    if not condition:
        return EVERY_ROLE
    match = _CONDITION.fullmatch(" ".join(condition.split()))
    if not match:
        return UNKNOWN
    for verb, guids in (match.group(1, 2), match.group(3, 4)):
        if verb == "write":
            return {g.strip().lower() for g in guids.split(",")}
    return EVERY_ROLE


def role_ways(facts, vault_id):
    """Assignments that let their holder give a stranger the keys."""
    ways, unsure = [], []
    for a in facts.assignments:
        if a.role is not None and a.role not in ROLE_GIVERS:
            continue
        inside = covers(a.scope, vault_id)
        if inside is False:
            continue
        allowed = may_hand_out(a.condition)
        limited = allowed is not EVERY_ROLE and allowed != UNKNOWN
        if limited and not allowed & {ID_BY_ROLE[r] for r in ROLE_GIVERS}:
            continue
        if a.role is None or inside == UNKNOWN or allowed == UNKNOWN:
            unsure.append(a)
        else:
            ways.append(a)
    return ways, unsure


def door(vault):
    """Is the vault's own network door open to anyone at all? YES, NO or UNKNOWN."""
    if vault.public == "Disabled":
        return NO
    if vault.default_action == "Deny" and not anyone(vault.ip_rules):
        return NO
    if vault.public == UNKNOWN or vault.default_action == UNKNOWN:
        return UNKNOWN
    return YES


def way_in(facts, service, vault_id):
    """Can the service reach the vault? Returns (YES/NO/UNKNOWN, why code, detail)."""
    if service["place"] == UNKNOWN:
        return UNKNOWN, "place", None
    vault, subnet = facts.vault, service["subnet"]
    if subnet:
        net = network_of(subnet)
        zones = [zone for zone, linked in facts.links if linked == net and zone.endswith("/" + ZONE_NAME)]
        if zones:
            records = [e for e in facts.endpoints if any(z in e["zones"] for z in zones)]
            if records:
                for endpoint in records:
                    if endpoint["subnet"] is None:
                        return UNKNOWN, "endpoint", None
                    there = network_of(endpoint["subnet"])
                    if there == net or {(net, there), (there, net)} <= facts.peerings:
                        return YES, "private", endpoint
                return NO, "unreachable", records[0]
            if vault.public == "Disabled":
                return NO, "no_record", None
            return UNKNOWN, "no_record", None
    through_rule = bool(subnet) and subnet.lower() in vault.subnet_rules
    if vault.public == "Disabled":
        return NO, "no_link" if subnet else "outside", None
    open_to_it = door(vault)
    if open_to_it == YES or through_rule and vault.public == "Enabled":
        return YES, "public", None
    if open_to_it == UNKNOWN:
        return UNKNOWN, "public_unknown", None
    return NO, "firewall", None


def data_permission(facts, service, need, vault_id):
    """(YES/NO/UNKNOWN, the assignment that decides it)."""
    if facts.vault.rbac is not True:
        return UNKNOWN, None
    principal, maybe = service["principal"], None
    if not principal:
        return UNKNOWN, None
    for a in facts.assignments:
        if a.principal is not None and not same(a.principal, principal):
            continue
        if a.role is not None and a.role not in DATA_ROLES[need]:
            continue
        inside = covers(a.scope, vault_id)
        if inside is True and a.role is not None and a.principal is not None:
            return YES, a
        if inside is not False:
            maybe = a
    return (UNKNOWN, maybe) if maybe else (NO, None)


def can_assign(facts, service):
    """Can the pipeline make every role assignment that this release contains? (state, the one it cannot)"""
    principal = service["principal"]
    mine = [a for a in facts.assignments if a.principal is None or same(a.principal, principal)]
    givers = [a for a in mine if a.role is None or a.role in ROLE_GIVERS]
    state, stuck = YES, None
    for wanted in facts.planned:
        best = NO
        for a in givers:
            if wanted.scope is None:
                inside = UNKNOWN
            else:
                inside = covers(a.scope, wanted.scope)
            allowed = may_hand_out(a.condition)
            guid = ID_BY_ROLE.get(wanted.role)
            if inside is False:
                continue
            if allowed is not EVERY_ROLE and allowed != UNKNOWN and guid is not None and guid not in allowed:
                continue
            sure = inside is True and a.role is not None and a.principal is not None
            sure = sure and (allowed is EVERY_ROLE or (allowed != UNKNOWN and guid is not None))
            if sure:
                best = YES
                break
            best = UNKNOWN
        if best == NO:
            return NO, wanted
        if best == UNKNOWN:
            state, stuck = UNKNOWN, wanted
    return state, stuck


def judge(facts, vault_id):
    """Everything the two lists need, without any words."""
    if facts.broken:
        return {"door": UNKNOWN, "ways": [], "unsure": [], "services": {}}
    ways, unsure = role_ways(facts, vault_id)
    services = {}
    for key, service in facts.services.items():
        way = way_in(facts, service, vault_id)
        permissions = {}
        for need in service["needs"]:
            if need == "assign_roles":
                permissions[need] = can_assign(facts, service)
            else:
                permissions[need] = data_permission(facts, service, need, vault_id)
        states = [way[0], *(p[0] for p in permissions.values())]
        state = "cut" if NO in states else "unknown" if UNKNOWN in states else "fine"
        services[key] = {"state": state, "way": way, "permissions": permissions, "service": service}
    return {"door": door(facts.vault), "ways": ways, "unsure": unsure, "services": services}
