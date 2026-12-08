"""Offline walkthrough of the three sites."""
from __future__ import annotations

from .data import get_customer
from .diagnose import diagnose
from .integrate import build_artifact, validate
from .plan import build_plan


def main() -> None:
    for cid in ("harbor", "northfield", "lakeside"):
        c = get_customer(cid)
        plan = build_plan(c)
        v = validate(c, build_artifact(c))
        print(f"\n== {c['name']}: {len(plan['tasks'])} tasks, {len(plan['risks'])} risks, "
              f"integration {'READY' if v['ready'] else 'BLOCKED'}")
        for f in v["failing"]:
            print(f"   {f['device']}: {f['check']} {f['detail']}")
        if not v["ready"]:
            d = diagnose("\n".join(c["logs"][v["failing"][0]["device"]]))
            print(f"   diagnosis: {d['cause']} -> {d['fix']}")


if __name__ == "__main__":
    main()
