from __future__ import annotations

import argparse
import sys

from embedded_analytics import engine
from embedded_analytics.data import TENANTS


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="analytics",
                                 description="Ask a question about one tenant's transfers")
    ap.add_argument("question")
    ap.add_argument("--tenant", default="t_halcyon", choices=sorted(TENANTS))
    ap.add_argument("--mode", default="rules", choices=["rules", "ai"])
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--sql", action="store_true", help="print the SQL that ran")
    a = ap.parse_args(argv)
    res = engine.answer(a.question, a.tenant, a.mode)
    if res["status"] != "ok":
        print(f"{res['status']}: {res['message']}", file=sys.stderr)
        return 2
    if a.csv:
        sys.stdout.write(engine.to_csv(res))
        return 0
    print(res["title"])
    for r in res["rows"]:
        print(f"  {r.get('group', ''):<28}{engine._fmt(res['spec']['metric'], r['value'])}")
    print(res["summary"])
    if a.sql:
        print(res["sql"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
