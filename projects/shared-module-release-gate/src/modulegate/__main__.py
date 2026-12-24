"""The same check for a pipeline: exits 1 when the release must not be published.

python -m modulegate --current modules/postgres@3.2.0 --candidate ./postgres --from 3.2.0 --to 3.3.0 --workspaces ./spaces

The workspace folder holds <name>.tf and <name>.tfstate.json for each workspace.
"""

import argparse
import sys
from pathlib import Path

from . import release
from .hcl import HclError
from .plan import InputError
from .versions import BadVersion


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="modulegate", description="Checks a shared Terraform module before release.")
    p.add_argument("--current", type=Path, required=True, help="folder with the module as it is published now")
    p.add_argument("--candidate", type=Path, required=True, help="folder with the module you want to publish")
    p.add_argument("--from", dest="base", required=True, help="version published now")
    p.add_argument("--to", required=True, help="version you want to publish")
    p.add_argument("--workspaces", type=Path, required=True, help="folder with <name>.tf and <name>.tfstate.json")
    p.add_argument("--moves", type=Path, help="write the missing moved blocks for the module to this file")
    a = p.parse_args(argv)

    def files(folder: Path) -> dict[str, str]:
        return {f.name: f.read_text() for f in folder.glob("*.tf")}

    try:
        spaces = [{"name": f.stem, "main": f.read_text(), "state": f.with_suffix(".tfstate.json").read_text()}
                  for f in sorted(a.workspaces.glob("*.tf"))]
        if not spaces:
            raise InputError(f"no workspaces in {a.workspaces}")
        r = release.check(files(a.current), files(a.candidate), a.base, a.to, spaces)
    except (HclError, InputError, BadVersion, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w in r["workspaces"]:
        gone = w["counts"].get("delete", 0) + w["counts"].get("replace", 0)
        print(f"{w['name']:<24} {w['pickup']:<7} {w['level']:<8} destroys {gone:<3} {w['headline']}")
    d = r["decision"]
    print(f"\n{ {'stop': 'DO NOT PUBLISH', 'hold': 'PUBLISH, WITH HOLDS', 'go': 'PUBLISH'}[d['status']] } {d['version']}")
    for reason in d["reasons"]:
        print(f"- {reason}")
    if r["fix"]["module"]:
        print(f"- {r['fix']['module_count']} moved blocks are missing from the module")
        if a.moves:
            a.moves.write_text(r["fix"]["module"])
    return 1 if d["status"] == "stop" else 0


if __name__ == "__main__":
    sys.exit(main())
