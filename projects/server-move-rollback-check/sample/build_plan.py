"""Cut src/movecheck/sample/plan.json out of `terraform test -json -verbose`, read from stdin.

A mocked provider cannot know which fields force a replacement, so the one on the public
address (a documented "forces new" field, zones) is marked here by hand.
"""

import json
import sys
from pathlib import Path

plans = [json.loads(line)["test_plan"] for line in sys.stdin if '"test_plan"' in line]
changes = plans[-1]["resource_changes"]
for resource in changes:
    if resource["address"] == "azurerm_public_ip.egress":
        change = resource["change"]
        assert change["before"]["zones"] and change["after"]["zones"] is None
        change["actions"] = ["delete", "create"]
        change["replace_paths"] = [["zones"]]
        change["after"] = {k: v for k, v in change["after"].items() if k not in ("id", "ip_address", "fqdn")}
        change["after_unknown"] = {"id": True, "ip_address": True, "fqdn": True}
        resource["action_reason"] = "replace_because_cannot_update"
    for side in ("before", "after"):
        values = resource["change"][side]
        resource["change"][side] = {k: v for k, v in values.items() if v is not None}
target = Path(__file__).parents[1] / "src/movecheck/sample/plan.json"
target.write_text(json.dumps({"format_version": "1.2", "resource_changes": changes}, indent=2) + "\n")
