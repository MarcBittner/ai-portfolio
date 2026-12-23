"""The tool contracts. Scope, ownership and group rules are enforced here, whoever the caller is."""

from collections.abc import Callable
from dataclasses import dataclass

from ticket_agent.world import APP_GROUPS, ARTICLES, CIS, PRIVILEGED_GROUPS, World


class ToolError(Exception):
    pass


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    scope: str
    params: tuple[str, ...]
    run: Callable
    writes: bool = False

    def schema(self) -> dict:
        return {"name": self.name, "description": self.description,
                "inputSchema": {"type": "object", "properties": {p: {"type": "string"} for p in self.params},
                                "required": list(self.params), "additionalProperties": False},
                "annotations": {"readOnlyHint": not self.writes}}


def _own(claims, user_id):
    if claims["role"] != "service_desk" and claims["sub"] != user_id:
        raise ToolError("an employee can only act on their own account and tickets")


def _user(world: World, user_id: str) -> dict:
    if user_id not in world.users:
        raise ToolError(f"no user record for {user_id!r}")
    return world.users[user_id]


def _ticket(world: World, claims: dict, number: str) -> dict:
    ticket = world.tickets.get(number)
    if not ticket:
        raise ToolError(f"no ticket {number!r}")
    _own(claims, ticket["caller_id"])
    return ticket


def search_knowledge(world, claims, query):
    words = set(query.lower().split())
    scored = sorted(((len(words & set((a["title"] + " " + a["text"]).lower().replace(".", " ").replace(",", " ").split())), k)
                     for k, a in ARTICLES.items()), reverse=True)
    return [{"id": k, "title": ARTICLES[k]["title"]} for n, k in scored[:2] if n]


def lookup_user(world, claims, user_id):
    _own(claims, user_id)
    return _user(world, user_id)


def get_ci(world, claims, ci):
    if ci not in CIS:
        raise ToolError(f"no configuration item {ci!r}")
    return CIS[ci]


def set_triage(world, claims, number, category, priority, assignment_group):
    ticket = _ticket(world, claims, number)
    ticket.update(category=category, priority=priority, assignment_group=assignment_group, state="In progress")
    return {"number": number, "category": category, "priority": priority}


def add_work_note(world, claims, number, note):
    _ticket(world, claims, number)["work_notes"].append(note)
    return {"number": number}


def unlock_account(world, claims, user_id):
    _own(claims, user_id)
    _user(world, user_id)["locked"] = False
    return {"user_id": user_id, "locked": False}


def reset_mfa(world, claims, user_id):
    _user(world, user_id)["mfa"] = "re-enrolment sent"
    return {"user_id": user_id, "mfa": "re-enrolment sent"}


def add_group_member(world, claims, user_id, group):
    if group in PRIVILEGED_GROUPS or group not in APP_GROUPS.values():
        raise ToolError(f"group {group!r} is not on the list this tool may change")
    groups = _user(world, user_id)["groups"]
    if group not in groups:
        groups.append(group)
    return {"user_id": user_id, "groups": groups}


def order_item(world, claims, user_id, item):
    _own(claims, user_id)
    if item != "standard-laptop":
        raise ToolError("only catalog standard items can be ordered")
    world.orders.append({"for": user_id, "item": item})
    return {"ordered": item}


def link_major_incident(world, claims, number):
    _ticket(world, claims, number)
    if number not in world.major_incident["children"]:
        world.major_incident["children"].append(number)
    return {"parent": world.major_incident["number"]}


def resolve_ticket(world, claims, number, resolution):
    ticket = _ticket(world, claims, number)
    ticket["state"] = "Resolved"
    ticket["work_notes"].append("Resolution: " + resolution)
    return {"number": number, "state": "Resolved"}


TOOLS = {t.name: t for t in (
    Tool("search_knowledge", "Find knowledge articles for a ticket.", "kb.read", ("query",), search_knowledge),
    Tool("lookup_user", "Read a user record.", "user.read", ("user_id",), lookup_user),
    Tool("get_ci", "Read a configuration item from the CMDB.", "cmdb.read", ("ci",), get_ci),
    Tool("set_triage", "Set category, priority and assignment group.", "ticket.write",
         ("number", "category", "priority", "assignment_group"), set_triage, True),
    Tool("add_work_note", "Add a work note to a ticket.", "ticket.write", ("number", "note"), add_work_note, True),
    Tool("unlock_account", "Unlock a user account.", "account.unlock", ("user_id",), unlock_account, True),
    Tool("reset_mfa", "Send a new multi-factor enrolment.", "mfa.reset", ("user_id",), reset_mfa, True),
    Tool("add_group_member", "Add a user to an application group.", "group.write", ("user_id", "group"), add_group_member, True),
    Tool("order_item", "Order a catalog item.", "catalog.order", ("user_id", "item"), order_item, True),
    Tool("link_major_incident", "Link a ticket to the open major incident.", "ticket.write", ("number",), link_major_incident, True),
    Tool("resolve_ticket", "Resolve a ticket.", "ticket.write", ("number", "resolution"), resolve_ticket, True),
)}
