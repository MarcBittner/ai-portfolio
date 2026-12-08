"""Illustrative content-only control used as the comparison column.

Reads the pasted bytes, applies the same label levels, and treats every AI or tool
destination as an uncategorised website. It has no lineage and no AI-tool catalogue.
"""

from . import policy
from .classify import classify, top_level
from .data import IN_SCOPE_GROUPS


def evaluate(case: dict) -> dict:
    if case["device_group"] not in IN_SCOPE_GROUPS:
        return {"decision": "out_of_scope", "labels": []}
    labels = classify(case["content"])
    return {"decision": policy.decide(top_level(labels), "unsanctioned_ai"), "labels": sorted(labels)}
