"""Offline walkthrough of the three prospects."""

from __future__ import annotations

from .data import get_customer
from .diagnose import diagnose
from .integrate import build_artifact, validate
from .plan import build_plan


def main() -> None:
    for cid in ("meridian", "tallgrass", "harborview"):
        c = get_customer(cid)
        plan = build_plan(c)
        v = validate(c, build_artifact(c))
        cov = ", ".join(f"{x['name']} {x['pct']}%" for x in plan["coverage"])
        print(f"\n== {c['name']}: {len(plan['risks'])} risks, potential coverage {cov}; design {'READY' if v['ready'] else 'BLOCKED'}")
        for f in v["findings"]:
            print(f"   finding: {f['finding']}")
        for f in v["failing"]:
            print(f"   {f['connector']}: {f['check']} {f['detail']}")
        for k in sorted({f["connector"] for f in v["failing"]}):
            if k in c["logs"]:
                d = diagnose("\n".join(c["logs"][k]))
                print(f"   diagnosis ({k}): {d['cause']} -> {d['fix']}")


if __name__ == "__main__":
    main()
