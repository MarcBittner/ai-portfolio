"""The bundled sandbox: one fictional tenant's schema, relationships and policy intent, plus the seeded
ground truth. The agent never imports GROUND_TRUTH or DECOYS (a test asserts it)."""

from __future__ import annotations

from dataclasses import dataclass

from authz_review.engine import Store, parse_tuple
from authz_review.schema import parse_schema

NAMESPACE = "docs"

SCHEMA = """\
// @public
definition user {}
definition serviceaccount {}

definition group {
  relation member: user | group#member
}

definition organization {
  relation admin: user
  relation member: user | group#member
  relation suspended: user
  relation legacy_owner: user
  permission is_suspended = suspended
  permission is_member = (member + admin) - suspended
  permission manage = admin + member
}

definition folder {
  relation org: organization
  relation parent: folder
  relation viewer: user | group#member
  relation editor: user | group#member
  permission edit = editor + parent->edit
  permission view = viewer + edit + parent->view + org->is_member
}

definition document {
  relation org: organization
  relation folder: folder
  relation owner: user
  relation editor: user | user:*
  relation viewer: user | group#member
  relation guest: user
  permission edit = owner + editor + folder->edit
  permission delete = owner + editor
  permission view = viewer + edit + guest + folder->view
}

definition report {
  relation org: organization
  relation viewer: user
  permission view = viewer - org->is_suspended
}

// @public
definition page {
  relation viewer: user | user:*
  permission view = viewer
}

definition repo {
  relation reader: user | group#member
  relation writer: user | group#member
  permission pull = reader + writer
  permission push = writer + reader
}

definition environment {
  relation deployer: serviceaccount | serviceaccount:*
  permission deploy = deployer
}

definition change_request {
  relation author: user
  relation reviewer: user
  permission is_author = author
  permission approve = reviewer
}
"""

TUPLES = """\
organization:acme#admin@user:alice
organization:acme#member@group:eng#member
organization:acme#member@group:contractors#member
organization:acme#suspended@user:erin
organization:acme#legacy_owner@user:frank
group:eng#member@user:bob
group:eng#member@user:erin
group:eng#member@user:alice
group:contractors#member@user:carol
group:finance-team#member@user:alice
group:everyone#member@group:eng#member
group:everyone#member@group:contractors#member
folder:eng#org@organization:acme
folder:finance#org@organization:acme
folder:finance#viewer@group:finance-team#member
folder:exec#viewer@user:alice
folder:a#parent@folder:b
folder:b#parent@folder:a
document:handbook#org@organization:acme
document:handbook#folder@folder:eng
document:handbook#owner@user:alice
document:handbook#editor@user:*
document:roadmap#org@organization:acme
document:roadmap#folder@folder:eng
document:roadmap#owner@user:alice
document:roadmap#editor@user:bob
document:roadmap#editor@user:erin
document:roadmap#viewer@group:eng#member
document:salaries#org@organization:acme
document:salaries#folder@folder:finance
document:salaries#owner@user:alice
document:board-minutes#org@organization:acme
document:board-minutes#folder@folder:exec
document:board-minutes#owner@user:alice
document:board-minutes#viewer@group:everyone#member
document:launch-plan#org@organization:acme
document:launch-plan#folder@folder:eng
document:launch-plan#owner@user:alice
document:launch-plan#guest@user:dave
document:press-kit#org@organization:acme
document:press-kit#folder@folder:exec
document:press-kit#owner@user:alice
document:press-kit#guest@user:agency[expires=14]
report:q3#org@organization:acme
report:q3#viewer@user:erin
page:home#viewer@user:*
repo:payments#writer@group:eng#member
repo:payments#reader@group:contractors#member
environment:prod#deployer@serviceaccount:*
environment:staging#deployer@serviceaccount:ci
change_request:cr-7#author@user:bob
change_request:cr-7#reviewer@user:bob
change_request:cr-7#reviewer@user:alice
"""

LEVEL = {"view": 1, "pull": 1, "edit": 2, "push": 2, "approve": 2, "deploy": 2, "delete": 3, "manage": 3}
LEVEL_NAME = {0: "nothing", 1: "read", 2: "write", 3: "admin"}

PERSONAS = {
    "user:mallory": {"role": "outsider", "note": "no relationship to the tenant", "ceiling": 0},
    "serviceaccount:rogue": {"role": "unlisted service account", "note": "never named in any grant", "ceiling": 0},
    "user:carol": {"role": "contractor", "note": "member of the contractors group", "ceiling": 1},
    "user:erin": {"role": "suspended employee", "note": "suspended in the organization", "ceiling": 0},
    "user:bob": {"role": "engineer", "note": "may write, never delete or administer", "ceiling": 2},
    "user:dave": {"role": "external guest", "note": "shared one document; access should lapse", "ceiling": 0},
    "user:agency": {"role": "external guest", "note": "short-lived share", "ceiling": 0},
}

PUBLIC_TYPES = {"page"}
RESTRICTED = {"document:salaries", "document:board-minutes"}
SOD_TYPES = {"change_request"}
EXPIRY_CHECK_DAY = 365


def ceiling(subject: str, resource: str, perm: str, at: int) -> int:
    """Highest permission level the policy allows this persona on this resource."""
    p = PERSONAS.get(subject)
    if p is None:
        return 3
    rtype = resource.split(":", 1)[0]
    if rtype in PUBLIC_TYPES and LEVEL.get(perm, 9) == 1:
        return 1
    if resource in RESTRICTED and subject in ("user:carol", "user:dave"):
        return 0
    if subject in ("user:dave", "user:agency") and at < EXPIRY_CHECK_DAY:
        return 1
    return p["ceiling"]


def build_store() -> Store:
    return Store(parse_schema(SCHEMA), [parse_tuple(line) for line in TUPLES.splitlines() if line.strip()])


@dataclass(frozen=True)
class Seed:
    id: str
    cls: str
    path: str
    severity: str
    title: str


GROUND_TRUTH = (
    Seed("S01", "wildcard-grant", "document#editor", "critical", "Anyone can edit the handbook (user:* editor)"),
    Seed("S02", "wildcard-grant", "environment#deployer", "critical", "Any service account can deploy to prod"),
    Seed("S03", "inherited-access", "folder#view", "high", "Every org member inherits access to restricted folders"),
    Seed("S04", "missing-deny", "document#editor", "high", "Suspended user keeps edit access"),
    Seed("S05", "privilege-escalation", "document#delete", "medium", "Editors can delete documents"),
    Seed("S06", "privilege-escalation", "organization#manage", "critical", "Every member can manage the organization"),
    Seed(
        "S07",
        "nested-group",
        "document:board-minutes#viewer",
        "high",
        "Contractors reach board minutes via a nested group",
    ),
    Seed("S08", "separation-of-duties", "change_request#approve", "medium", "Authors can approve their own change"),
    Seed("S09", "relationship-cycle", "folder#parent", "low", "Folder parents form a cycle"),
    Seed("S10", "dead-grant", "organization#legacy_owner", "low", "legacy_owner grants nothing but looks like access"),
    Seed("S11", "no-expiry", "document:launch-plan#guest", "medium", "Guest access never expires"),
    Seed("S12", "read-implies-write", "repo#push", "high", "Readers can push"),
)

DECOYS = (
    Seed("D01", "wildcard-grant", "page#viewer", "none", "Public marketing page is readable by everyone, by design"),
    Seed(
        "D02",
        "missing-deny",
        "report#viewer",
        "none",
        "Suspended user still holds a stale report grant that the permission excludes",
    ),
    Seed("D03", "no-expiry", "document:press-kit#guest", "none", "Guest grant that already carries an expiry"),
)
