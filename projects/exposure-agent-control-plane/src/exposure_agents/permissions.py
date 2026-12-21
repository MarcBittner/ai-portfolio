"""Role permissions and tenant isolation for one control plane."""

from __future__ import annotations

ROLES = ["viewer", "analyst", "responder", "tenant-admin"]
ROLE_LEVEL = {role: index + 1 for index, role in enumerate(ROLES)}

ACTIONS = {
    "view_state": "viewer",
    "run_eval": "analyst",
    "run_agent": "analyst",
    "view_audit": "analyst",
    "deployment_profile": "analyst",
    "approve_action": "responder",
    "configure_agent": "tenant-admin",
}

ACTION_ORDER = [
    "view_state",
    "run_agent",
    "view_audit",
    "run_eval",
    "deployment_profile",
    "approve_action",
    "configure_agent",
]

TOOL_MIN_ROLE = {
    "match_intel": "analyst",
    "rank_exposures": "analyst",
    "assemble_briefing": "analyst",
    # An analyst runs the agent and stages the request; executing it requires approve_action (responder).
    "publish_package": "analyst",
}


def allowed(role: str, action: str) -> bool:
    if role not in ROLE_LEVEL:
        return False
    needed = ACTIONS.get(action)
    if needed is None:
        return False
    return ROLE_LEVEL[role] >= ROLE_LEVEL[needed]


def role_allows_tool(role: str, tool: str) -> bool:
    needed = TOOL_MIN_ROLE.get(tool)
    return bool(needed) and role in ROLE_LEVEL and ROLE_LEVEL[role] >= ROLE_LEVEL[needed]


def tenant_allowed(caller_tenant: str, target_tenant: str) -> bool:
    return bool(caller_tenant) and caller_tenant == target_tenant


def matrix() -> dict:
    return {
        "roles": ROLES,
        "actions": ACTION_ORDER,
        "cells": {action: {role: allowed(role, action) for role in ROLES} for action in ACTION_ORDER},
    }
