#!/usr/bin/env python3
"""Fail if a fresh run of make-plans.py differs from the committed files."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def normal(path):
    document = json.loads(path.read_text())
    document.pop("timestamp", None)
    # Terraform writes this list in random order.
    if "relevant_attributes" in document:
        document["relevant_attributes"].sort(key=json.dumps)
    return json.dumps(document, sort_keys=True)


fresh = pathlib.Path(sys.argv[1])
stale = [
    str(p.relative_to(fresh))
    for p in sorted(fresh.glob("*/*.json"))
    if not (HERE / p.relative_to(fresh)).is_file() or normal(p) != normal(HERE / p.relative_to(fresh))
]
if stale or not list(fresh.glob("*/plan.json")):
    sys.exit(f"committed plans are stale, run make-plans.py: {stale}")
print("committed plans match a fresh run")
