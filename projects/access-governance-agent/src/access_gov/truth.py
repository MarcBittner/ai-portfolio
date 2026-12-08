"""Seeded ground truth. The agent never imports this module (a test asserts it)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Seed:
    id: str
    cls: str
    loc: str
    severity: str
    title: str


GROUND_TRUTH = (
    Seed("S01", "terminated-active", "g01", "critical", "terminated engineer still org-owner, token used 2 days ago"),
    Seed("S02", "dormant", "g05", "high", "PowerUser on production unused for 241 days"),
    Seed("S03", "dormant", "g12", "high", "BigQuery admin unused for 118 days"),
    Seed("S04", "excessive", "g16", "high", "CRM admin, only reads"),
    Seed("S05", "excessive", "g07", "high", "ETL role is AdministratorAccess, uses two S3 actions"),
    Seed("S06", "orphaned", "g21", "high", "agent token whose owner left 33 days ago"),
    Seed("S07", "orphaned", "g10", "medium", "service account with no owner, still writing to S3"),
    Seed("S08", "token-hygiene", "g17", "medium", "agent token that never expires"),
    Seed("S09", "excessive", "g04", "high", "review agent holds admin:org and delete_repo, only reads"),
    Seed("S10", "mcp-tool-excess", "g23", "high", "agent granted shell.exec, fs.write and unrestricted fetch, never used"),
    Seed("S11", "shared-credential", "g11", "medium", "deploy token used by two people from three networks"),
    Seed("S12", "sod", "m.santos", "high", "same person creates and approves payments"),
)

DECOYS = (
    Seed("D1", "dormant", "g09", "none", "break-glass admin: unused by design, drilled 62 days ago"),
    Seed("D2", "excessive", "g08", "none", "backup role has four powerful actions and uses all four"),
    Seed("D3", "dormant", "g13", "none", "BigQuery admin on parental leave, returns in 42 days"),
)
