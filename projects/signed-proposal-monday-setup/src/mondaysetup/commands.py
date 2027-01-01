"""The requests and cmdlets as they would be sent. Nothing here opens a connection."""

import re

from mondaysetup.billing import Item


def email(person: str) -> str:
    return f"{person.lower()}@example.org"


def _quoted(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def deal(client: str, amount: str | None) -> dict:
    properties = {"dealname": client, "dealstage": "closedwon", "pipeline": "default"}
    if amount:
        properties["amount"] = amount
    return {"request": "POST /crm/v3/objects/deals", "body": {"properties": properties}}


def line_item(item: Item) -> dict:
    properties = {"name": item.name, "quantity": "1", "price": f"{item.price:.2f}"}
    if item.recurring:
        properties["recurringbillingfrequency"] = "monthly"
        properties["hs_recurring_billing_period"] = f"P{item.months}M"
        properties["hs_recurring_billing_start_date"] = item.start.isoformat()
    else:
        properties["name"] += f", due {item.start.isoformat()}"
    link = {"to": {"id": "{deal-id}"}, "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 20}]}
    return {"request": "POST /crm/v3/objects/line_items", "body": {"properties": properties, "associations": [link]}}


def mailbox(client: str, people: list[str]) -> list[dict]:
    alias = re.sub(r"[^a-z0-9]", "", client.lower())
    lines = [f"New-Mailbox -Shared -Name {_quoted(client)} -DisplayName {_quoted(client)} -Alias {alias}"]
    lines += [
        f"Add-MailboxPermission -Identity {alias} -User {_quoted(email(p))} -AccessRights FullAccess"
        " -InheritanceType All"
        for p in people
    ]
    return [{"line": line} for line in lines]


def _new_folder(parent: str, name: str) -> dict:
    return {
        "request": f"POST /v1.0/drives/{{drive-id}}/items/{{{parent}}}/children",
        "body": {"name": name, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"},
    }


def folder(client: str, group: str, people: list[str], payroll: bool) -> list[dict]:
    parent = group.lower().replace(" ", "-") + "-folder-id"
    calls = [_new_folder(parent, client)]
    calls.append({
        "request": "POST /v1.0/drives/{drive-id}/items/{new-folder-id}/invite",
        "body": {
            "recipients": [{"email": email(p)} for p in people],
            "roles": ["write"],
            "requireSignIn": True,
            "sendInvitation": False,
        },
    })
    if payroll:
        calls.append(_new_folder("new-folder-id", "Payroll"))
    calls.append({"request": "GET /v1.0/drives/{drive-id}/items/{new-folder-id}/permissions", "body": None})
    return calls
