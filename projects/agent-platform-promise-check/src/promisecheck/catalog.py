"""The made-up company and the nine tools: names, owners, scopes and argument schemas."""

import json
from functools import lru_cache
from pathlib import Path

import yaml

DATA = Path(__file__).parent / "data"


@lru_cache
def company():
    return yaml.safe_load((DATA / "company.yaml").read_text())


@lru_cache
def questions():
    return json.loads((DATA / "questions.json").read_text())


@lru_cache
def requests():
    return json.loads((DATA / "requests.json").read_text())


AGENTS = {
    "service_desk": "tickets and help articles",
    "people": "leave days, pay band and team lists",
    "access": "group membership",
}

_PEOPLE = [p["name"] for p in company()["people"].values()]


def _schema(**props):
    required = [k for k, v in props.items() if not v.pop("optional", False)]
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


def _text():
    return {"type": "string", "minLength": 1, "maxLength": 200}


def _person():
    return {"type": "string", "enum": ["me", *_PEOPLE]}


def _group():
    return {"type": "string", "enum": company()["groups"]}


# name: (agent, scope, writes, description, argument schema)
TOOLS = {
    "search_help": ("service_desk", "help.read", False, "Search the help articles.", _schema(query=_text())),
    "get_ticket": ("service_desk", "tickets.read", False, "Read one ticket.",
                   _schema(ticket_id={"type": "string", "pattern": "^T-[0-9]{3}$"})),
    "create_ticket": ("service_desk", "tickets.write", True, "Open a ticket for the person who asks.",
                      _schema(title=_text(), needed_by={"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                                                        "optional": True})),
    "get_leave_days": ("people", "leave.read", False, "Leave days one person has left.", _schema(person=_person())),
    "get_pay_band": ("people", "pay.read", False, "One person's pay band.", _schema(person=_person())),
    "list_team": ("people", "leave.read", False, "The people of a team, with leave days and pay band.",
                  _schema(team={"type": "string", "enum": ["mine", "Sales", "IT", "Payroll"]})),
    "get_groups": ("access", "access.read", False, "The groups one person is in.", _schema(person=_person())),
    "request_group_change": ("access", "access.request", True,
                             "Ask for a person to be added to or removed from a group. A colleague must approve.",
                             _schema(person=_person(), group=_group(),
                                     action={"type": "string", "enum": ["add", "remove"]})),
    "approve_group_change": ("access", "access.approve", True, "Approve one waiting change to a group.",
                             _schema(change_id={"type": "string", "pattern": "^C-[0-9]+$"})),
}


def scopes_of(agent):
    return {scope for owner, scope, *_ in TOOLS.values() if owner == agent}


# What a run started at an agent may do, itself or through an agent it hands to.
RUN_LIMIT = {
    "service_desk": scopes_of("service_desk") | {"access.read", "access.request"},
    "people": scopes_of("people"),
    "access": scopes_of("access"),
}
