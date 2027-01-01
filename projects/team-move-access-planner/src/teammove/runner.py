"""Carries a plan out over SCIM, one write at a time, and can be run again after it stops."""

from dataclasses import dataclass

import httpx

from . import data, plan
from .tools_server import PATCH, USER


@dataclass(frozen=True)
class Step:
    kind: str  # remove, account, add
    right: str

    @property
    def tool(self):
        return data.tool_of(self.right)

    def label(self):
        tool = data.TOOLS[self.tool][0]
        if self.kind == "account":
            return f"{tool}: open an account"
        verb = "give" if self.kind == "add" else "take away"
        return f"{tool}: {verb} “{data.RIGHTS[self.right]}”"


class Stop(Exception):
    pass


class Tool:
    """A client for one tool's SCIM service."""

    def __init__(self, client, base, tool):
        self.client, self.base, self.name = client, base, data.TOOLS[tool][0]

    def send(self, method, path, **kwargs):
        response = self.client.request(method, self.base + path, **kwargs)
        if response.status_code >= 300:
            raise Stop(f"{self.name} answered with error {response.status_code}.")
        return response

    def call(self, method, path, **kwargs):
        try:
            return self.send(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise Stop(f"{self.name} did not answer.") from exc

    def user(self, username):
        found = self.call("GET", "/Users", params={"filter": f'userName eq "{username}"'}).json()
        return found["Resources"][0] if found["Resources"] else None

    def groups(self):
        return {g["displayName"]: g for g in self.call("GET", "/Groups").json()["Resources"]}

    def patch(self, path, operation):
        self.call("PATCH", path, json={"schemas": [PATCH], "Operations": [operation]})


def tool_clients(client, tools, tenant):
    return {t: Tool(client, tools.base_url(t, tenant), t) for t in data.TOOLS}


def holdings(clients, person_id):
    """What the six tools say the person holds, and the state of each account."""
    held, accounts = set(), {}
    for key, tool in clients.items():
        user = tool.user(data.username(person_id))
        accounts[key] = None if user is None else user["active"]
        if user is None:
            continue
        groups = tool.groups()
        for right, name in data.RIGHTS.items():
            if data.tool_of(right) == key and any(m["value"] == user["id"] for m in groups[name]["members"]):
                held.add(right)
    return held, accounts


def monday_steps(made):
    """Forbidden partners leave first, then accounts open, then new rights arrive."""
    removals = [Step("remove", line["right_key"]) for line in made["take"] + made["ask"] if line["rule"]]
    adds = []
    for line in made["give"]:
        adds += [Step("account", line["right_key"]), Step("add", line["right_key"])]
    seen, steps = set(), removals
    for step in adds:
        if step.kind == "account" and (step.tool in seen or step.tool not in made["new_tools"]):
            continue
        if step.kind == "account":
            seen.add(step.tool)
        steps.append(step)
    return steps


def end_steps(made, decisions):
    first = {line["right_key"] for line in made["take"] + made["ask"] if line["rule"]}
    return [Step("remove", r) for r in plan.taken(made, decisions) if r not in first]


def perform(step, clients, person_id, stays_open=frozenset()):
    """Returns "done", or "already done" when the tool shows there is nothing to send."""
    tool = clients[step.tool]
    user = tool.user(data.username(person_id))
    if step.kind == "account":
        if user and user["active"]:
            return "already done"
        if user:
            tool.patch(f"/Users/{user['id']}", {"op": "replace", "path": "active", "value": True})
        else:
            tool.call("POST", "/Users", json={"schemas": [USER], "userName": data.username(person_id),
                                              "displayName": data.PEOPLE[person_id]["name"]})
        return "done"

    groups = tool.groups()
    group = groups[data.RIGHTS[step.right]]
    member = user is not None and any(m["value"] == user["id"] for m in group["members"])
    if step.kind == "add":
        if member:
            return "already done"
        for other, rule in plan.partners(step.right):
            theirs = clients[data.tool_of(other)]
            account = theirs.user(data.username(person_id))
            if account and any(m["value"] == account["id"] for m in theirs.groups()[data.RIGHTS[other]]["members"]):
                raise Stop(f"Blocked before sending. {rule}")
        tool.patch(f"/Groups/{group['id']}", {"op": "add", "path": "members", "value": [{"value": user["id"]}]})
        return "done"

    sent = False
    if member:
        tool.patch(f"/Groups/{group['id']}", {"op": "remove", "path": f'members[value eq "{user["id"]}"]'})
        sent = True
    # A tool where nothing is left costs a seat for no reason, so the account is closed with the last right.
    if user and user["active"] and step.tool not in stays_open and not any(
            m["value"] == user["id"] for g in tool.groups().values() for m in g["members"]):
        tool.patch(f"/Users/{user['id']}", {"op": "replace", "path": "active", "value": False})
        sent = True
    return "done" if sent else "already done"


def run(steps, clients, person_id, stays_open):
    """Stops at the first step that fails. Returns the steps with their outcome and a message."""
    results = [{"label": s.label(), "right_key": s.right, "kind": s.kind, "status": "not done"} for s in steps]
    for index, step in enumerate(steps):
        try:
            results[index]["status"] = perform(step, clients, person_id, stays_open)
        except Stop as stop:
            results[index]["status"] = "failed"
            return results, str(stop)
    return results, None
