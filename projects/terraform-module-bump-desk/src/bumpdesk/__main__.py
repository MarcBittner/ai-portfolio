"""Command line for a pipeline: `python -m bumpdesk <folder>` ends with 1 while any unit is not cleared by its plan."""

import sys
from pathlib import Path

from .estate import HclError, PlanError, load
from .gate import analyse
from .package import fix_text


def main(folder: str) -> int:
    root = Path(folder)
    files = {
        str(p.relative_to(root)): p.read_text(errors="replace") for p in root.rglob("*")
        if p.is_file() and ".terragrunt-cache" not in p.parts and (p.suffix == ".json" or p.name == "terragrunt.hcl")
    }
    try:
        result = analyse(load(files), {}, {}, lambda *_: None)
    except (PlanError, HclError) as error:
        print(error, file=sys.stderr)
        return 2
    except (KeyError, TypeError, AttributeError, ValueError, IndexError, RecursionError):
        print("A file has the outline of a plan, but not the content Terraform writes.", file=sys.stderr)
        return 2
    for path, unit in result["units"].items():
        print(f"{unit['status']:8} {path}")
        for reason in unit["reasons"]:
            print(f"         {reason}")
        if fix_text(unit):
            print("\n" + fix_text(unit))
    return 0 if all(u["status"] == "cleared" for u in result["units"].values()) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m bumpdesk <folder with plans and terragrunt.hcl files>")
    sys.exit(main(sys.argv[1]))
