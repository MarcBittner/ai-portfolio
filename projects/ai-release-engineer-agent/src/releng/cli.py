"""Command line: analyze an environment directory and print the findings and the plan."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from releng.data import ENV_DIR, load
from releng.detect import detect
from releng.planner import plan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="releng", description=__doc__)
    ap.add_argument("--dir", type=Path, default=ENV_DIR,
                    help="folder with manifest.json, sbom.json, lock.json, catalog.json, "
                         "advisories.json")
    args = ap.parse_args(argv)
    env = load(args.dir)
    found = detect(env)
    for f in found:
        print(f"[{f['severity']:8}] {f['pkg']}: {f['title']}\n           {f['evidence']}")
    for c in plan(env):
        gate = "pass" if not c.blocked else "BLOCKED: " + "; ".join(c.blocked)
        print(f"\n{c.id} {c.title}  (rebuilds {c.blast['rebuilt']}, gate {gate})")
        print("\n".join(c.diff()))
    print(f"\n{len(found)} findings in {len(env.pkgs)} packages")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
