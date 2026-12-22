import json
import sys

plan = json.load(sys.stdin)
keep = ("actions", "before", "after", "after_unknown")
json.dump(
    {
        "format_version": plan["format_version"],
        "terraform_version": plan["terraform_version"],
        "resource_changes": [
            {
                **{k: r[k] for k in ("address", "type", "name")},
                "change": {k: r["change"].get(k) for k in keep},
            }
            for r in plan["resource_changes"]
        ],
    },
    sys.stdout,
    indent=1,
)
